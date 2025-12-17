"""
agents/orchestrator.py
LangGraph-based orchestrator for RFP processing workflow
"""

from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
import operator

from agents.sales_agent import process_rfp_url
from agents.technical_agent import match_rfp_with_products, calculate_spec_match_percentage, assess_company_capability
from agents.pricing_agent import calculate_pricing
from db import rfps_collection, products_collection
from bson import ObjectId
from datetime import datetime


# Define the state that will be passed between agents
class RFPWorkflowState(TypedDict):
    url: str
    catalogue_uploaded: bool
    
    # Sales Agent outputs
    sales_complete: bool
    top_3_rfps: list
    selected_rfp_id: str
    selected_rfp: dict
    
    # Technical Agent outputs
    technical_complete: bool
    technical_analysis: dict
    matched_products: list
    spec_match_percentage: float
    
    # Pricing Agent outputs
    pricing_complete: bool
    pricing_breakdown: dict
    grand_total: float
    
    # Final outputs
    workflow_complete: bool
    final_report: dict
    errors: Annotated[list, operator.add]


def sales_agent_node(state: RFPWorkflowState) -> RFPWorkflowState:
    """
    Sales Agent: Scrape RFP, extract info, prioritize top 3
    """
    try:
        # Process the RFP URL
        rfp_doc = process_rfp_url(state["url"])
        
        # Get top 3 RFPs after recalculation
        top_rfps = list(
            rfps_collection.find({"is_top": True})
            .sort("created_at", -1)
            .limit(3)
        )
        
        # Convert ObjectId to string for JSON serialization
        for rfp in top_rfps:
            rfp["_id"] = str(rfp["_id"])
        
        # Auto-select the best RFP (first one with highest priority)
        selected_rfp = top_rfps[0] if top_rfps else rfp_doc
        if "_id" in rfp_doc and not isinstance(rfp_doc["_id"], str):
            rfp_doc["_id"] = str(rfp_doc["_id"])
        
        return {
            **state,
            "sales_complete": True,
            "top_3_rfps": top_rfps,
            "selected_rfp_id": selected_rfp["_id"],
            "selected_rfp": selected_rfp,
        }
        
    except Exception as e:
        return {
            **state,
            "sales_complete": False,
            "errors": [f"Sales Agent Error: {str(e)}"]
        }


def technical_agent_node(state: RFPWorkflowState) -> RFPWorkflowState:
    """
    Technical Agent: Match RFP requirements with product catalogue using NLP
    """
    try:
        rfp = state["selected_rfp"]
        
        # Get all products from catalogue
        products = list(products_collection.find())
        
        # Perform NLP-based matching (cosine similarity)
        matches = match_rfp_with_products(rfp, products)
        
        # Calculate overall spec match percentage
        spec_match = calculate_spec_match_percentage(matches)
        
        # Get stock availability
        total_stock = sum(m.get("stock_quantity", 0) for m in matches)
        
        # Assess company capability
        capability_assessment = assess_company_capability(spec_match, total_stock)
        
        technical_analysis = {
            "spec_match_percentage": spec_match,
            "total_products_matched": len(matches),
            "total_stock_available": total_stock,
            "recommendation": capability_assessment["recommendation"],
            "company_capability": capability_assessment["capability"]
        }
        
        return {
            **state,
            "technical_complete": True,
            "technical_analysis": technical_analysis,
            "matched_products": matches[:10],  # Top 10 matches
            "spec_match_percentage": spec_match,
        }
        
    except Exception as e:
        return {
            **state,
            "technical_complete": False,
            "errors": [f"Technical Agent Error: {str(e)}"]
        }


def pricing_agent_node(state: RFPWorkflowState) -> RFPWorkflowState:
    """
    Pricing Agent: Calculate detailed pricing breakdown using LLM
    """
    try:
        rfp = state["selected_rfp"]
        matched_products = state["matched_products"]
        
        # Calculate pricing using the pricing agent
        pricing_data = calculate_pricing(rfp, matched_products)
        
        return {
            **state,
            "pricing_complete": True,
            "pricing_breakdown": pricing_data,
            "grand_total": pricing_data.get("grand_total", 0),
        }
        
    except Exception as e:
        return {
            **state,
            "pricing_complete": False,
            "errors": [f"Pricing Agent Error: {str(e)}"]
        }


def master_agent_node(state: RFPWorkflowState) -> RFPWorkflowState:
    """
    Master Agent: Consolidate all results into final report
    """
    try:
        final_report = {
            "rfp_details": {
                "id": state["selected_rfp"]["_id"],
                "title": state["selected_rfp"].get("project_title"),
                "buyer": state["selected_rfp"].get("buyer_name"),
                "deadline": state["selected_rfp"].get("submission_deadline_text"),
                "budget": state["selected_rfp"].get("budget"),
                "url": state["selected_rfp"].get("url"),
            },
            "sales_summary": {
                "total_rfps_analyzed": len(state["top_3_rfps"]),
                "top_3_rfps": state["top_3_rfps"],
            },
            "technical_summary": state["technical_analysis"],
            "matched_products": state["matched_products"],
            "pricing_summary": state["pricing_breakdown"],
            "recommendation": {
                "proceed": state["spec_match_percentage"] >= 40,
                "confidence": "High" if state["spec_match_percentage"] >= 60 else "Medium" if state["spec_match_percentage"] >= 40 else "Low",
                "estimated_value": state["grand_total"],
            },
            "generated_at": datetime.utcnow().isoformat(),
        }
        
        # Store final report in database
        rfps_collection.update_one(
            {"_id": ObjectId(state["selected_rfp_id"])},
            {
                "$set": {
                    "final_report": final_report,
                    "status": "COMPLETED",
                    "workflow_completed_at": final_report["generated_at"]
                }
            }
        )
        
        return {
            **state,
            "workflow_complete": True,
            "final_report": final_report,
        }
        
    except Exception as e:
        return {
            **state,
            "workflow_complete": False,
            "errors": [f"Master Agent Error: {str(e)}"]
        }


# Build the LangGraph workflow
def create_rfp_workflow():
    """
    Create the sequential workflow graph
    """
    workflow = StateGraph(RFPWorkflowState)
    
    # Add nodes
    workflow.add_node("sales_agent", sales_agent_node)
    workflow.add_node("technical_agent", technical_agent_node)
    workflow.add_node("pricing_agent", pricing_agent_node)
    workflow.add_node("master_agent", master_agent_node)
    
    # Define the flow
    workflow.set_entry_point("sales_agent")
    workflow.add_edge("sales_agent", "technical_agent")
    workflow.add_edge("technical_agent", "pricing_agent")
    workflow.add_edge("pricing_agent", "master_agent")
    workflow.add_edge("master_agent", END)
    
    return workflow.compile()


# Main execution function
def execute_rfp_workflow(url: str, catalogue_uploaded: bool = True):
    """
    Execute the complete RFP workflow
    Returns a generator that yields state updates for real-time UI updates
    """
    workflow = create_rfp_workflow()
    
    initial_state = {
        "url": url,
        "catalogue_uploaded": catalogue_uploaded,
        "sales_complete": False,
        "top_3_rfps": [],
        "selected_rfp_id": None,
        "selected_rfp": {},
        "technical_complete": False,
        "technical_analysis": {},
        "matched_products": [],
        "spec_match_percentage": 0.0,
        "pricing_complete": False,
        "pricing_breakdown": {},
        "grand_total": 0.0,
        "workflow_complete": False,
        "final_report": {},
        "errors": [],
    }
    
    # Execute workflow and yield intermediate states
    for state_update in workflow.stream(initial_state):
        yield state_update