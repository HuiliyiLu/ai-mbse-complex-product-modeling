# 文件名: rag_pipelines.py
from langchain_chroma import Chroma
from src.llm_client import LLMClient   # 新增：统一封装 LLM 调用
from src.validators import validate_and_fix

import json


def retrieve_from_kb(db: Chroma, query: str):
    """从统一知识库检索最相关内容"""
    retriever = db.as_retriever(search_kwargs={"k": 3})
    docs = retriever.get_relevant_documents(query)
    return "\n\n".join([doc.page_content for doc in docs])


def generate_bdd_json(requirement: str, db: Chroma, llm: LLMClient):
    """生成BDD结构图JSON"""
    print("\n--- 正在为 BDD 执行RAG流程 ---")
    context = retrieve_from_kb(db, requirement)

    system_prompt = """You are an expert systems engineer. RETURN ONLY A SINGLE VALID JSON OBJECT following schema:
{ "diagram_type":"BDD", "elements":[{"id","name","stereotype"}], "connectors":[{"source","target","type","confidence"}] }
# 约束说明（MANDATORY RULES）：
1. "elements.stereotype" 必须为 "block"（固定值，表示SysML标准组件类型，不可修改）；
2. "connectors.type" 仅可从以下SysML标准关系类型中选择：
   - composition：组合关系（整体包含部分，部分无法脱离整体独立存在，如飞行控制计算机与导航模块）；
   - aggregation：聚合关系（整体包含部分，部分可脱离整体独立存在，如“汽车与备胎”）；
   - association：关联关系（组件间的交互连接，组件相互独立，如飞行控制计算机与执行器系统）；
   - generalization：泛化关系（子类继承父类，如“导航模块”与“高精度导航模块”）；
3. "id" 需采用“B+数字”格式（如B1、B2，确保唯一性）。

FEW-SHOT EXAMPLE:
Input: "The system consists of a Flight Control Computer, which contains a Navigation Module and a Control Module. The Flight Control Computer communicates with the Actuator System."
Output:
{"diagram_type":"BDD","elements":[{"id":"B1","name":"Flight Control Computer","stereotype":"block"},{"id":"B2","name":"Navigation Module","stereotype":"block"},{"id":"B3","name":"Control Module","stereotype":"block"},{"id":"B4","name":"Actuator System","stereotype":"block"}],"connectors":[{"source":"B1","target":"B2","type":"composition","confidence":0.98},{"source":"B1","target":"B3","type":"composition","confidence":0.97},{"source":"B1","target":"B4","type":"association","confidence":0.95}]}
Do NOT output anything other than the JSON object."""

    user_prompt = f"Context:\n{context}\n\nRequirement:\n{requirement}"

    raw = llm.chat(system_prompt, user_prompt)
    ok, result = validate_and_fix(llm, llm.model, system_prompt, user_prompt, raw)
    if not ok:
        with open("outputs/raw/bdd_failed.json", "w", encoding="utf-8") as f:
            f.write(str(raw))
        return None
    return result


def generate_requirements_json(requirement: str, db: Chroma, llm: LLMClient):
    """生成需求图JSON"""
    print("\n--- 正在为需求图执行RAG流程 ---")
    context = retrieve_from_kb(db, requirement)

    system_prompt = """You are an expert systems engineer. RETURN ONLY A SINGLE VALID JSON OBJECT following schema:
{ "diagram_type":"Requirements", "requirements":[{"id","text"}], "relationships":[{"source","target","type","confidence"}] }
# 约束说明（MANDATORY RULES）：
1. "requirements.id" 必须采用"REQ-数字"格式（如REQ-01、REQ-02，确保唯一性）；
2. "relationships.type" 仅可从以下SysML标准需求关系中选择：
   - deriveReqt：派生关系（子需求从父需求分解而来，如“停止机器人”派生自“监测区域”）；
   - containReqt：包含关系（父需求包含子需求，如“系统安全需求”包含“人员保护需求”）；
   - satisfy：满足关系（需求被设计元素满足，如“传感器精度需求”被“激光传感器”满足）；
   - verify：验证关系（需求通过测试用例验证，如“响应时间需求”通过“压力测试”验证）。

FEW-SHOT EXAMPLE:
Input: "System shall monitor areas...stop robot within 500 ms."
Output:
{"diagram_type":"Requirements","requirements":[{"id":"REQ-01","text":"System shall monitor defined work areas for personnel entry."},{"id":"REQ-02","text":"When personnel enters a dangerous area, system must stop the robot within 500 ms."}],"relationships":[{"source":"REQ-01","target":"REQ-02","type":"deriveReqt","confidence":0.98}]}
Do NOT output anything other than the JSON object."""

    user_prompt = f"Context:\n{context}\n\nRequirement:\n{requirement}"

    raw = llm.chat(system_prompt, user_prompt)
    ok, result = validate_and_fix(llm, llm.model, system_prompt, user_prompt, raw)
    if not ok:
        with open("outputs/raw/requirements_failed.json", "w", encoding="utf-8") as f:
            f.write(str(raw))
        return None
    return result


def generate_sequence_json(requirement: str, db: Chroma, llm: LLMClient):
    """生成序列图JSON"""
    print("\n--- 正在为序列图执行RAG流程 ---")
    context = retrieve_from_kb(db, requirement)

    system_prompt = """You are an expert systems engineer. RETURN ONLY A SINGLE VALID JSON OBJECT following schema:
{ "diagram_type":"Sequence", "participants":[{"name","type"}], "messages":[{"sequence_number","source","target","name","message_type"}] }
# 约束说明（MANDATORY RULES）：
1. "participants" 需包含"name"（参与者名称）和"type"（参与者类型，如"actor"、"component"）；
2. "messages.sequence_number" 必须是从1开始的连续整数（如1、2、3，表示消息执行顺序）；
3. "messages.message_type" 仅可从以下SysML标准消息类型中选择：
   - sync：同步消息（发送方需等待接收方响应，如前端调用接口）；
   - async：异步消息（发送方无需等待响应，如传感器推送数据）；
   - reply：响应消息（对同步消息的反馈，如接口返回结果）；
4. "source"和"target"必须是"participants"中存在的名称。

FEW-SHOT EXAMPLE:
Input: "When the user requests account balance, the frontend calls the AccountAPI, the AccountAPI queries the Database, returns balance, and the frontend displays it."
Output:
{"diagram_type":"Sequence","participants":[{"name":"User","type":"actor"},{"name":"Frontend","type":"component"},{"name":"AccountAPI","type":"component"},{"name":"Database","type":"component"}],"messages":[{"sequence_number":1,"source":"User","target":"Frontend","name":"requestBalance()","message_type":"sync"},{"sequence_number":2,"source":"Frontend","target":"AccountAPI","name":"GET /account/balance","message_type":"sync"},{"sequence_number":3,"source":"AccountAPI","target":"Database","name":"queryBalance(userId)","message_type":"sync"},{"sequence_number":4,"source":"Database","target":"AccountAPI","name":"balanceResult","message_type":"reply"},{"sequence_number":5,"source":"AccountAPI","target":"Frontend","name":"200 OK {balance}","message_type":"reply"},{"sequence_number":6,"source":"Frontend","target":"User","name":"displayBalance({balance})","message_type":"reply"}]}
Do NOT output anything other than the JSON object."""

    user_prompt = f"Context:\n{context}\n\nRequirement:\n{requirement}"

    raw = llm.chat(system_prompt, user_prompt)
    ok, result = validate_and_fix(llm, llm.model, system_prompt, user_prompt, raw)
    if not ok:
        with open("outputs/raw/sequence_failed.json", "w", encoding="utf-8") as f:
            f.write(str(raw))
        return None
    return result
