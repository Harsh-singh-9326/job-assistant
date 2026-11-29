import datetime
from typing import Optional, Dict, Any, Union

# Trusted ISO 4217 currency rates against INR with fixed rate date tracking
EXCHANGE_RATES_TO_INR = {
    "INR": 1.0,
    "USD": 85.50,
    "EUR": 92.20,
    "GBP": 108.40,
    "AUD": 55.60,
    "CAD": 61.30,
    "SGD": 63.80,
    "AED": 23.28,
    "JPY": 0.56,
}

EXCHANGE_RATE_DATE = "2026-11-28"

def format_indian_number(num: Union[int, float]) -> str:
    """
    Formats a number according to the Indian numbering system:
    The rightmost three digits are grouped together, and preceding digits are grouped in pairs of two.
    e.g. 300000 -> 3,00,000
         1250000 -> 12,50,000
         10000000 -> 1,00,00,000
    """
    if num is None:
        return ""
    
    # Round to nearest integer for clean display
    num_int = int(round(num))
    if num_int < 0:
        return f"-{format_indian_number(-num_int)}"
        
    s = str(num_int)
    if len(s) <= 3:
        return s
        
    last3 = s[-3:]
    remaining = s[:-3]
    
    parts = []
    while len(remaining) > 2:
        parts.insert(0, remaining[-2:])
        remaining = remaining[:-2]
    if remaining:
        parts.insert(0, remaining)
        
    return ",".join(parts) + "," + last3


class CurrencyService:
    def __init__(self):
        self.rates = EXCHANGE_RATES_TO_INR
        self.rate_date = EXCHANGE_RATE_DATE
        self.default_currency = "INR"
        self.default_country = "India"

    def get_rate_to_inr(self, currency_code: str) -> float:
        code = (currency_code or "INR").upper().strip()
        if code not in self.rates:
            # If unknown currency, fallback to USD rate default assumption with log
            return self.rates.get("USD", 85.50)
        return self.rates[code]

    def format_salary_inr(
        self,
        amount: Optional[Union[int, float]],
        period: str = "annual",
        show_symbol: bool = True
    ) -> str:
        """
        Formats salary in INR with Indian number formatting.
        Never returns ₹0 for unknown amounts.
        """
        if amount is None or amount <= 0:
            return "Competitive / Not Disclosed"
            
        formatted_num = format_indian_number(amount)
        symbol = "₹" if show_symbol else "INR "
        
        period_str = period.lower().strip()
        if period_str in ["hourly", "hour", "hr"]:
            suffix = " per hour"
        elif period_str in ["monthly", "month", "mo"]:
            suffix = " per month"
        else:
            suffix = " per year"
            
        return f"{symbol}{formatted_num}{suffix}"

    def convert_to_inr(
        self,
        amount: Optional[Union[int, float]],
        from_currency: str = "USD",
        period: str = "annual"
    ) -> Dict[str, Any]:
        """
        Converts any ISO 4217 currency to INR, preserving original amount and returning exchange details.
        """
        if amount is None or amount <= 0:
            return {
                "has_salary": False,
                "display_text": "Competitive / Not Disclosed",
                "inr_amount": None,
                "original_amount": None,
                "original_currency": (from_currency or "INR").upper(),
                "exchange_rate": 1.0,
                "rate_date": self.rate_date,
                "period": period
            }
            
        curr_upper = (from_currency or "INR").upper().strip()
        rate = self.get_rate_to_inr(curr_upper)
        inr_amount = amount * rate
        
        # Period normalized
        norm_period = "annual"
        if period.lower() in ["monthly", "month", "mo"]:
            norm_period = "monthly"
        elif period.lower() in ["hourly", "hour", "hr"]:
            norm_period = "hourly"
            
        inr_formatted = self.format_salary_inr(inr_amount, period=norm_period)
        
        # Original formatted
        if curr_upper == "INR":
            orig_formatted = inr_formatted
            display_text = inr_formatted
        else:
            orig_formatted = f"{curr_upper} {amount:,.0f} per {norm_period.replace('ly', '')}"
            display_text = f"{inr_formatted} (Orig: {orig_formatted})"
            
        return {
            "has_salary": True,
            "original_amount": amount,
            "original_currency": curr_upper,
            "original_formatted": orig_formatted,
            "inr_amount": round(inr_amount, 2),
            "inr_formatted": inr_formatted,
            "display_text": display_text,
            "exchange_rate": rate,
            "rate_date": self.rate_date,
            "period": norm_period
        }

    def format_range_inr(
        self,
        min_amount: Optional[float],
        max_amount: Optional[float],
        currency: str = "USD",
        period: str = "annual"
    ) -> Dict[str, Any]:
        """Formats a range (min - max) into INR display and conversion metadata."""
        if not min_amount and not max_amount:
            return {
                "has_salary": False,
                "display_text": "Competitive / Not Disclosed",
                "currency": "INR",
                "inr_min": None,
                "inr_max": None
            }
            
        curr = (currency or "INR").upper()
        rate = self.get_rate_to_inr(curr)
        
        inr_min = round(min_amount * rate, 2) if min_amount else None
        inr_max = round(max_amount * rate, 2) if max_amount else None
        
        period_str = "per year"
        if period in ["monthly", "month"]:
            period_str = "per month"
        elif period in ["hourly", "hour"]:
            period_str = "per hour"
            
        if inr_min and inr_max:
            inr_text = f"₹{format_indian_number(inr_min)} - ₹{format_indian_number(inr_max)} {period_str}"
            orig_text = f"{curr} {min_amount:,.0f} - {max_amount:,.0f}" if curr != "INR" else ""
        elif inr_min:
            inr_text = f"From ₹{format_indian_number(inr_min)} {period_str}"
            orig_text = f"From {curr} {min_amount:,.0f}" if curr != "INR" else ""
        else:
            inr_text = f"Up to ₹{format_indian_number(inr_max)} {period_str}"
            orig_text = f"Up to {curr} {max_amount:,.0f}" if curr != "INR" else ""
            
        if curr != "INR" and orig_text:
            display_text = f"{inr_text} (Orig: {orig_text})"
        else:
            display_text = inr_text
            
        return {
            "has_salary": True,
            "inr_min": inr_min,
            "inr_max": inr_max,
            "display_text": display_text,
            "currency": curr,
            "exchange_rate": rate,
            "rate_date": self.rate_date,
            "period": period
        }


currency_service = CurrencyService()
