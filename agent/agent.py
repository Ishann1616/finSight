import os
from dotenv import load_dotenv
load_dotenv()

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.prebuilt import create_react_agent
from langgraph.prebuilt.chat_agent_executor import AgentState
from agent.tools import (
    get_spending_summary,
    get_recent_transactions,
    get_monthly_total,
    semantic_search_transactions,
    check_affordability,
    get_sip_summary,
    calculate_sip_corpus,
    get_fund_recommendations,
    get_emi_summary,
    get_tax_estimate,
    get_loan_advice,
    get_bank_recommendations
)
from agent.memory import load_history, save_exchange


class FinSightAgentState(AgentState):
    user_id: int

def get_agent_executor(user_id:int) :
    llm= ChatOpenAI(
        model="nvidia/nemotron-3.5-lightning-30b-a3b",
        openai_api_key=os.getenv("NVIDIA_API_KEY"),
        openai_api_base="https://integrate.api.nvidia.com/v1",
        temperature=0
    )

    tools=[
        get_spending_summary,
        get_recent_transactions,
        get_monthly_total,
        semantic_search_transactions,
        check_affordability,
        get_sip_summary,
        calculate_sip_corpus,
        get_fund_recommendations,
        get_emi_summary,
        get_tax_estimate,
        get_loan_advice,
        get_bank_recommendations
    ]
    
    agent = create_react_agent(llm, tools=tools, state_schema=FinSightAgentState)
    return agent

def run_agent(user_id: int, message: str, *, persist_history: bool = True) -> str:
    agent = get_agent_executor(user_id)

    history = load_history(user_id) if persist_history else []

    messages =[]
    for m in history:
        if m["role"] == "human":
            messages.append(HumanMessage(content=m["content"]))
        else:
            messages.append(AIMessage(content=m["content"]))

    messages.append(HumanMessage(content=message))

    response = agent.invoke({"messages": messages, "user_id": user_id})
    answer = response["messages"][-1].text

    if persist_history:
        save_exchange(user_id, message, answer)

    return answer
