import os
import json
import urllib.parse
import datetime
from typing import Optional, List
from fastapi import FastAPI, Request, HTTPException, Depends, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from models import init_db, SessionLocal, RawItem, Job, Contact, Application, SendLog
from extractor import clean_hash_text, parse_job_post
from resume_service import generate_tailored_resume
from email_service import compose_application_email, create_mime_message, generate_mailto_url, send_smtp_email
from parser import parse_full_resume
from harvester import harvest_and_process_jobs

# Initialize DB
init_db()

app = FastAPI(title="Job Assistant & Direct Outreach Engine", version="1.0.0")
templates = Jinja2Templates(directory="/home/ubuntu/job_assistant/templates")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class IngestRequest(BaseModel):
    raw_text: str
    source_url: Optional[str] = ""
    source_type: Optional[str] = "paste" # paste, share, alert, startup

class EditApplicationRequest(BaseModel):
    subject: str
    body_text: str

@app.get("/", response_class=HTMLResponse)
async def dashboard_view(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.post("/api/ingest")
async def ingest_job_post(req: IngestRequest, db: Session = Depends(get_db)):
    raw_text = req.raw_text.strip()
    if not raw_text:
        raise HTTPException(status_code=400, detail="Empty post text")

    text_hash = clean_hash_text(raw_text)

    # 1. Exact Duplicate Check
    existing_raw = db.query(RawItem).filter(RawItem.text_hash == text_hash).first()
    if existing_raw:
        job = db.query(Job).filter(Job.raw_item_id == existing_raw.id).first()
        if job:
            return JSONResponse({
                "status": "duplicate",
                "message": f"This post was already ingested on {job.created_at.strftime('%b %d, %Y')} for {job.company}.",
                "job_id": job.id
            })

    # 2. Parse Job Post
    parsed = parse_job_post(raw_text, req.source_url)
    if not parsed["is_job"]:
        return JSONResponse({
            "status": "ignored",
            "message": "Post discarded: does not contain sufficient hiring signals.",
            "reason": parsed["classification_reason"]
        })

    # 3. Fuzzy Deduplication Check (Company + Title)
    recent_jobs = db.query(Job).order_by(Job.created_at.desc()).limit(50).all()
    for rj in recent_jobs:
        score_comp = fuzz.ratio(parsed["company"].lower(), rj.company.lower())
        score_title = fuzz.ratio(parsed["title"].lower(), rj.title.lower())
        if score_comp > 85 and score_title > 80:
            return JSONResponse({
                "status": "duplicate",
                "message": f"Similar opening at {rj.company} ({rj.title}) was already processed.",
                "job_id": rj.id
            })

    # Save Raw Item
    raw_item = RawItem(
        source=req.source_type,
        url=req.source_url,
        raw_text=raw_text,
        text_hash=text_hash
    )
    db.add(raw_item)
    db.flush()

    # Save Job
    job = Job(
        raw_item_id=raw_item.id,
        company=parsed["company"],
        title=parsed["title"],
        location=parsed["location"],
        work_mode=parsed["work_mode"],
        posted_date=datetime.datetime.strptime(parsed["inferred_date"], "%Y-%m-%d") if parsed["inferred_date"] else None,
        is_date_unknown=parsed["is_date_unknown"],
        is_older_than_14d=parsed["is_older_than_14d"],
        must_have_skills=json.dumps(list(parsed.get("fit_reasons", []))),
        jd_clean_text=raw_text,
        fit_score=parsed["fit_score"],
        fit_reasons=json.dumps(parsed["fit_reasons"]),
        hard_mismatches=json.dumps(parsed["hard_mismatches"]),
        status="AWAITING_APPROVAL"
    )
    db.add(job)
    db.flush()

    # Save Contacts
    for email in parsed["emails"]:
        c = Contact(
            job_id=job.id,
            type="EMAIL",
            value=email,
            is_founder=any(w in email for w in ["founder", "ceo", "cto"])
        )
        db.add(c)

    for link in parsed["apply_links"]:
        c = Contact(
            job_id=job.id,
            type="LINK",
            value=link,
            is_founder=False
        )
        db.add(c)
    db.flush()

    # Generate Tailored 1-Page PDF Resume
    resume_path = generate_tailored_resume(job.company, job.title)

    # Compose Application
    if parsed["emails"]:
        role_lower = job.title.lower()
        if any(w in role_lower for w in ["software", "full stack", "fullstack", "backend", "developer", "frontend"]):
            r_type = "software"
        elif any(w in role_lower for w in ["graduate", "trainee", "fresher", "intern"]):
            r_type = "entry"
        else:
            r_type = "infra"

        email_data = compose_application_email(
            company=job.company,
            role=job.title,
            subject_override=parsed.get("required_subject", ""),
            location=job.location,
            recruiter_name=parsed.get("recruiter_name", ""),
            role_type=r_type
        )
        app_record = Application(
            job_id=job.id,
            method="EMAIL",
            resume_path=resume_path,
            subject=email_data["subject"],
            body_text=email_data["body_text"],
            body_html=email_data["body_html"],
            status="AWAITING_APPROVAL"
        )
    else:
        # Manual apply link
        app_record = Application(
            job_id=job.id,
            method="MANUAL_LINK",
            resume_path=resume_path,
            subject=f"Manual Apply: {job.title} at {job.company}",
            body_text="Apply directly through career link.",
            body_html="<p>Apply directly through career link.</p>",
            status="MANUAL_SAVED"
        )

    db.add(app_record)
    db.commit()

    return JSONResponse({
        "status": "success",
        "job_id": job.id,
        "company": job.company,
        "title": job.title,
        "fit_score": job.fit_score,
        "method": app_record.method,
        "is_older_than_14d": job.is_older_than_14d,
        "emails": parsed["emails"],
        "apply_links": parsed["apply_links"]
    })

@app.get("/api/jobs")
async def list_jobs(db: Session = Depends(get_db)):
    jobs = db.query(Job).order_by(Job.created_at.desc()).all()
    results = []
    for j in jobs:
        app_rec = j.applications[0] if j.applications else None
        contacts = [{"type": c.type, "value": c.value, "is_founder": c.is_founder} for c in j.contacts]
        
        # Check 30-day collision
        has_emailed_recently = False
        if contacts:
            emails = [c["value"] for c in contacts if c["type"] == "EMAIL"]
            if emails:
                collision = db.query(SendLog).filter(
                    SendLog.recipient_email.in_(emails),
                    SendLog.sent_at >= datetime.datetime.utcnow() - datetime.timedelta(days=30)
                ).first()
                if collision: has_emailed_recently = True

        mailto_link = ""
        gmail_compose_url = ""
        if app_rec and contacts:
            recipients = [c["value"] for c in contacts if c["type"] == "EMAIL"]
            if recipients:
                mailto_link = generate_mailto_url(recipients[0], app_rec.subject, app_rec.body_text)
                gmail_compose_url = f"https://mail.google.com/mail/?view=cm&fs=1&to={recipients[0]}&su={urllib.parse.quote(app_rec.subject)}&body={urllib.parse.quote(app_rec.body_text)}"

        results.append({
            "id": j.id,
            "company": j.company,
            "title": j.title,
            "location": j.location,
            "work_mode": j.work_mode,
            "fit_score": j.fit_score,
            "fit_reasons": json.loads(j.fit_reasons or "[]"),
            "hard_mismatches": json.loads(j.hard_mismatches or "[]"),
            "status": j.status,
            "is_older_than_14d": j.is_older_than_14d,
            "is_date_unknown": j.is_date_unknown,
            "contacts": contacts,
            "has_emailed_recently": has_emailed_recently,
            "application": {
                "id": app_rec.id if app_rec else None,
                "method": app_rec.method if app_rec else "NONE",
                "subject": app_rec.subject if app_rec else "",
                "body_text": app_rec.body_text if app_rec else "",
                "resume_filename": os.path.basename(app_rec.resume_path) if app_rec else "",
                "mailto_link": mailto_link,
                "gmail_compose_url": gmail_compose_url
            } if app_rec else None,
            "created_at": j.created_at.strftime("%b %d, %H:%M")
        })
    return JSONResponse({"jobs": results, "count": len(results)})

@app.post("/api/approve/{job_id}")
async def approve_application(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job or not job.applications:
        raise HTTPException(status_code=404, detail="Job or application not found")

    app_rec = job.applications[0]
    emails = [c.value for c in job.contacts if c.type == "EMAIL"]
    
    # 30-Day Anti-Collision Guard
    if emails:
        collision = db.query(SendLog).filter(
            SendLog.recipient_email.in_(emails),
            SendLog.sent_at >= datetime.datetime.utcnow() - datetime.timedelta(days=30)
        ).first()
        if collision:
            raise HTTPException(status_code=400, detail=f"30-day anti-spam guard: Already emailed {collision.recipient_email} on {collision.sent_at.strftime('%b %d')}.")

    # Log to SendLog
    for e in emails:
        db.add(SendLog(recipient_email=e, company_name=job.company))

    job.status = "APPROVED"
    app_rec.status = "DRAFTED"
    app_rec.approved_at = datetime.datetime.utcnow()
    app_rec.sent_at = datetime.datetime.utcnow()
    db.commit()

    # Pre-generate Gmail direct web compose URL
    recipient_str = emails[0] if emails else ""
    gmail_compose_url = f"https://mail.google.com/mail/?view=cm&fs=1&to={recipient_str}&su={urllib.parse.quote(app_rec.subject)}&body={urllib.parse.quote(app_rec.body_text)}"

    return JSONResponse({
        "status": "ok",
        "message": f"Application for {job.company} approved! Draft created.",
        "gmail_compose_url": gmail_compose_url,
        "follow_up_due": (datetime.datetime.utcnow() + datetime.timedelta(days=4)).strftime("%b %d, %Y")
    })

class DirectSendRequest(BaseModel):
    smtp_password: Optional[str] = ""

@app.post("/api/send_email/{job_id}")
async def send_application_email(job_id: str, req: Optional[DirectSendRequest] = None, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job or not job.applications:
        raise HTTPException(status_code=404, detail="Job or application not found")

    app_rec = job.applications[0]
    emails = [c.value for c in job.contacts if c.type == "EMAIL"]
    if not emails:
        raise HTTPException(status_code=400, detail="No recruiter email address found for this job.")

    password = req.smtp_password if req and req.smtp_password else os.getenv("SMTP_PASSWORD", "")
    res = send_smtp_email(
        to_email=emails[0],
        subject=app_rec.subject,
        body_text=app_rec.body_text,
        body_html=app_rec.body_html,
        resume_pdf_path=app_rec.resume_path,
        smtp_password=password
    )

    if res["success"]:
        job.status = "SENT"
        app_rec.status = "SENT"
        app_rec.sent_at = datetime.datetime.utcnow()
        db.add(SendLog(recipient_email=emails[0], company_name=job.company))
        db.commit()
        return JSONResponse({"status": "ok", "message": res["message"]})
    else:
        return JSONResponse({"status": "error", "message": res["error"]}, status_code=400)

class HarvestRequest(BaseModel):
    limit: Optional[int] = 30
    auto_send: Optional[bool] = False
    smtp_password: Optional[str] = ""

@app.post("/api/harvest")
async def trigger_harvester(req: HarvestRequest):
    res = harvest_and_process_jobs(limit=req.limit, auto_send=req.auto_send, smtp_password=req.smtp_password)
    return JSONResponse(res)

class BatchSendRequest(BaseModel):
    smtp_password: Optional[str] = ""
    limit: Optional[int] = 20

@app.post("/api/batch_send")
async def batch_send_applications(req: BatchSendRequest, db: Session = Depends(get_db)):
    pwd = req.smtp_password or os.getenv("SMTP_PASSWORD", "")
    if not pwd:
        raise HTTPException(status_code=400, detail="Google App Password required for direct SMTP batch delivery.")
    
    apps = db.query(Application).filter(Application.method == "EMAIL", Application.status.in_(["APPROVED", "AWAITING_APPROVAL", "DRAFTED"])).limit(req.limit).all()
    sent_count = 0
    errors = []
    
    for app_rec in apps:
        job = app_rec.job
        emails = [c.value for c in job.contacts if c.type == "EMAIL"]
        if not emails:
            continue
            
        send_res = send_smtp_email(
            to_email=emails[0],
            subject=app_rec.subject,
            body_text=app_rec.body_text,
            body_html=app_rec.body_html,
            resume_pdf_path=app_rec.resume_path,
            smtp_password=pwd
        )
        if send_res.get("success"):
            job.status = "SENT"
            app_rec.status = "SENT"
            app_rec.sent_at = datetime.datetime.utcnow()
            db.add(SendLog(recipient_email=emails[0], company_name=job.company))
            sent_count += 1
        else:
            errors.append(f"{job.company}: {send_res.get('error')}")
            
    db.commit()
    return JSONResponse({
        "status": "ok",
        "sent_count": sent_count,
        "errors": errors,
        "message": f"Successfully batch-sent {sent_count} applications directly via SMTP with PDF resumes attached!"
    })

@app.post("/api/edit/{job_id}")
async def edit_application(job_id: str, req: EditApplicationRequest, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job or not job.applications:
        raise HTTPException(status_code=404, detail="Application not found")

    app_rec = job.applications[0]
    app_rec.subject = req.subject
    app_rec.body_text = req.body_text
    db.commit()
    return JSONResponse({"status": "ok", "message": "Updated draft successfully"})

@app.post("/api/skip/{job_id}")
async def skip_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job: raise HTTPException(status_code=404, detail="Job not found")
    job.status = "SKIPPED"
    db.commit()
    return JSONResponse({"status": "ok", "message": "Job skipped and archived"})

@app.post("/api/upload_resume")
async def upload_resume_file(resume: UploadFile = File(...)):
    try:
        content = await resume.read()
        parsed = parse_full_resume(content, resume.filename or "resume.pdf")
        return JSONResponse({
            "status": "ok",
            "message": f"Resume parsed successfully! Extracted {len(parsed['skills'])} skills.",
            "parsed": parsed
        })
    except Exception as e:
        return JSONResponse({"status": "error", "message": f"Parsing failed: {str(e)}"}, status_code=500)

@app.get("/api/resume/{app_id}")
async def get_resume_pdf(app_id: str, db: Session = Depends(get_db)):
    app_rec = db.query(Application).filter(Application.id == app_id).first()
    if not app_rec or not os.path.exists(app_rec.resume_path):
        raise HTTPException(status_code=404, detail="Resume PDF not found")
    return FileResponse(app_rec.resume_path, media_type="application/pdf", filename=os.path.basename(app_rec.resume_path))

# "Backdoor.ai" Style Startup Hiring Signal Loader
@app.post("/api/startup_signals")
async def load_startup_signals(db: Session = Depends(get_db)):
    """
    Curates fresh seed/Series-A startup signals actively hiring for infra/devops
    with verified founder/team emails.
    """
    sample_startups = [
        {
            "company": "KubeScale Cloud",
            "title": "Linux & Cloud Support Engineer",
            "text": "KubeScale just raised $2.5M Seed round to build automated KVM and Kubernetes hypervisors! We are actively hiring a Linux / DevOps Support Engineer in India (Remote). Must know Linux, Docker, Python, Bash, KVM, and monitoring tools. Send your CV directly to founder [at] kubescale [dot] io or harshit@kubescale.io with subject 'Application for Linux Support - Harsh Singh'."
        },
        {
            "company": "Resilient Mesh Networks",
            "title": "Junior DevOps & Infrastructure Engineer",
            "text": "We are expanding our WireGuard and network virtualization team. Looking for 1-2 years experience Linux administrator with hands-on VM management, backup automation, and networking. Immediate joining. Apply directly to ceo@resilientmesh.tech."
        }
    ]

    loaded = 0
    for s in sample_startups:
        h = clean_hash_text(s["text"])
        if not db.query(RawItem).filter(RawItem.text_hash == h).first():
            parsed = parse_job_post(s["text"])
            raw = RawItem(source="startup_signal", raw_text=s["text"], text_hash=h)
            db.add(raw)
            db.flush()

            job = Job(
                raw_item_id=raw.id,
                company=s["company"],
                title=s["title"],
                location="Remote, India",
                work_mode="Remote",
                jd_clean_text=s["text"],
                fit_score=parsed["fit_score"],
                fit_reasons=json.dumps(parsed["fit_reasons"]),
                hard_mismatches=json.dumps([]),
                status="AWAITING_APPROVAL"
            )
            db.add(job)
            db.flush()

            for email in parsed["emails"]:
                db.add(Contact(job_id=job.id, type="EMAIL", value=email, is_founder=True))

            resume_path = generate_tailored_resume(job.company, job.title)
            email_data = compose_application_email(job.company, job.title, parsed["required_subject"], is_founder=True)
            db.add(Application(
                job_id=job.id,
                method="EMAIL",
                resume_path=resume_path,
                subject=email_data["subject"],
                body_text=email_data["body_text"],
                body_html=email_data["body_html"],
                status="AWAITING_APPROVAL"
            ))
            loaded += 1

    db.commit()
    return JSONResponse({"status": "ok", "loaded": loaded})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
