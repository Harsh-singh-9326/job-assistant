// Helper utilities for Indian Rupee (INR) and Indian Numbering System

export function formatIndianNumber(num: number): string {
  if (num === null || num === undefined || isNaN(num)) return '';
  const numInt = Math.round(num);
  if (numInt < 0) return `-${formatIndianNumber(-numInt)}`;
  
  const s = numInt.toString();
  if (s.length <= 3) return s;
  
  const last3 = s.slice(-3);
  let remaining = s.slice(0, -3);
  const parts: string[] = [];
  
  while (remaining.length > 2) {
    parts.unshift(remaining.slice(-2));
    remaining = remaining.slice(0, -2);
  }
  if (remaining.length > 0) {
    parts.unshift(remaining);
  }
  
  return parts.join(',') + ',' + last3;
}

export function formatSalaryINR(
  amount: number | null | undefined,
  period: string = 'annual'
): string {
  if (amount === null || amount === undefined || amount <= 0) {
    return 'Competitive / Not Disclosed';
  }

  const formatted = formatIndianNumber(amount);
  const periodLower = (period || 'annual').toLowerCase().trim();
  
  let suffix = 'per year';
  if (periodLower.includes('month') || periodLower === 'mo') {
    suffix = 'per month';
  } else if (periodLower.includes('hour') || periodLower === 'hr') {
    suffix = 'per hour';
  }

  return `₹${formatted} ${suffix}`;
}

export function formatSalaryRangeINR(
  minAmount: number | null | undefined,
  maxAmount: number | null | undefined,
  currency: string = 'INR',
  period: string = 'annual'
): string {
  if (!minAmount && !maxAmount) {
    return 'Competitive / Not Disclosed';
  }

  const periodLower = (period || 'annual').toLowerCase().trim();
  const suffix = periodLower.includes('month') ? 'per month' : (periodLower.includes('hour') ? 'per hour' : 'per year');

  if (minAmount && maxAmount) {
    return `₹${formatIndianNumber(minAmount)} - ₹${formatIndianNumber(maxAmount)} ${suffix}`;
  }
  if (minAmount) {
    return `From ₹${formatIndianNumber(minAmount)} ${suffix}`;
  }
  return `Up to ₹${formatIndianNumber(maxAmount!)} ${suffix}`;
}
