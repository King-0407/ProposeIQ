"""
agents/pricing_agent.py
AI-powered pricing calculation agent
"""

import json
from openai import OpenAI
from config import OPENAI_API_KEY

client = OpenAI(api_key=OPENAI_API_KEY)


def calculate_pricing(rfp: dict, matched_products: list) -> dict:
    """
    Calculate comprehensive pricing breakdown for the RFP
    
    Args:
        rfp: RFP document with budget and scope
        matched_products: List of matched products with SKU, name, quantity, price
    
    Returns:
        Detailed pricing breakdown with grand total
    """
    
    # Extract budget from RFP (if available)
    budget_str = rfp.get("budget", "Not specified")
    
    # Prepare product list for LLM
    products_summary = []
    for i, product in enumerate(matched_products[:10], 1):
        products_summary.append({
            "sku": product.get("sku", f"SKU-{i}"),
            "name": product.get("name", "Product"),
            "match_score": product.get("match_score", 0.8),
            "estimated_quantity": product.get("quantity", 100),
            "estimated_unit_price": product.get("estimated_unit_price", 850),
        })
    
    # Use LLM to generate realistic pricing
    prompt = f"""
You are a pricing expert for a cables & wires manufacturing company.

RFP Details:
- Project: {rfp.get("project_title", "Untitled")}
- Buyer: {rfp.get("buyer_name", "Unknown")}
- Scope: {rfp.get("scope_short", "Not specified")}
- Budget: {budget_str}

Matched Products:
{json.dumps(products_summary, indent=2)}

Generate a detailed pricing breakdown with:
1. Line items (product description, unit price, quantity, total amount)
2. Subtotal
3. Testing charges (2-5% of subtotal)
4. Acceptance charges (1-3% of subtotal)
5. Transportation costs (3-5% of subtotal)
6. Insurance (1-2% of subtotal)
7. GST/Taxes (18% of subtotal + charges)
8. Grand Total

Make pricing realistic based on:
- Cable/wire industry standards
- Match scores (higher match = competitive pricing)
- RFP budget constraints (stay within 80-95% of budget if specified)

Return ONLY a valid JSON object with this structure:
{{
  "line_items": [
    {{"description": "Product Name (Qty units)", "unit_price": 850, "quantity": 500, "amount": 425000}}
  ],
  "subtotal": 900000,
  "testing_charges": 25000,
  "acceptance_charges": 15000,
  "transportation": 35000,
  "insurance": 12000,
  "taxes_gst": 162000,
  "grand_total": 1149000,
  "delivery_timeline": "45 days",
  "warranty": "12 months",
  "payment_terms": "30-60-10",
  "notes": "Competitive pricing aligned with industry standards"
}}

IMPORTANT: Return ONLY the JSON object, no markdown, no explanation, no code blocks.
"""

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )
        
        content = response.choices[0].message.content.strip()
        
        # Remove markdown code blocks if present
        if content.startswith("```"):
            lines = content.split("\n")
            content = "\n".join(lines[1:-1]) if len(lines) > 2 else content
            if content.startswith("json"):
                content = content[4:].strip()
        
        content = content.replace("```", "").strip()
        
        pricing_data = json.loads(content)
        
        return pricing_data
        
    except Exception as e:
        # Fallback to basic calculation if LLM fails
        print(f"LLM pricing failed: {e}, using fallback")
        
        subtotal = 0
        line_items = []
        
        for product in matched_products[:5]:
            qty = product.get("quantity", 100)
            unit_price = product.get("estimated_unit_price", 850)
            amount = qty * unit_price
            subtotal += amount
            
            line_items.append({
                "description": f"{product.get('name', 'Product')} ({qty} units)",
                "unit_price": unit_price,
                "quantity": qty,
                "amount": amount
            })
        
        testing = int(subtotal * 0.03)
        acceptance = int(subtotal * 0.02)
        transport = int(subtotal * 0.04)
        insurance = int(subtotal * 0.015)
        base_for_tax = subtotal + testing + acceptance + transport + insurance
        gst = int(base_for_tax * 0.18)
        grand_total = base_for_tax + gst
        
        return {
            "line_items": line_items,
            "subtotal": subtotal,
            "testing_charges": testing,
            "acceptance_charges": acceptance,
            "transportation": transport,
            "insurance": insurance,
            "taxes_gst": gst,
            "grand_total": grand_total,
            "delivery_timeline": "45 days",
            "warranty": "12 months",
            "payment_terms": "30-60-10",
            "notes": "Standard pricing calculation"
        }


def format_currency(amount: float) -> str:
    """Format amount as Indian currency"""
    return f"₹{amount:,.2f}"


def generate_pricing_report(pricing_data: dict) -> str:
    """Generate a formatted pricing report string"""
    report = []
    report.append("=" * 60)
    report.append("PRICING BREAKDOWN")
    report.append("=" * 60)
    
    report.append("\nLine Items:")
    report.append("-" * 60)
    for item in pricing_data.get("line_items", []):
        report.append(f"{item['description']:<40} {format_currency(item['amount']):>15}")
    
    report.append("-" * 60)
    report.append(f"{'Subtotal':<40} {format_currency(pricing_data['subtotal']):>15}")
    report.append(f"{'Testing Charges':<40} {format_currency(pricing_data['testing_charges']):>15}")
    report.append(f"{'Acceptance Charges':<40} {format_currency(pricing_data['acceptance_charges']):>15}")
    report.append(f"{'Transportation':<40} {format_currency(pricing_data['transportation']):>15}")
    report.append(f"{'Insurance':<40} {format_currency(pricing_data['insurance']):>15}")
    report.append(f"{'GST (18%)':<40} {format_currency(pricing_data['taxes_gst']):>15}")
    report.append("=" * 60)
    report.append(f"{'GRAND TOTAL':<40} {format_currency(pricing_data['grand_total']):>15}")
    report.append("=" * 60)
    
    report.append(f"\nDelivery Timeline: {pricing_data.get('delivery_timeline', 'TBD')}")
    report.append(f"Warranty: {pricing_data.get('warranty', 'TBD')}")
    report.append(f"Payment Terms: {pricing_data.get('payment_terms', 'TBD')}")
    
    return "\n".join(report)