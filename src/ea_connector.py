# 文件: src/ea_connector.py
import win32com.client
import json
import sys
import traceback
from typing import Dict

# --- 日志辅助 ---
def print_info(msg): print(f"➜ {msg}")
def print_success(msg): print(f"✔ {msg}")
def print_error(msg): print(f"✖ {msg}", file=sys.stderr)
def print_warn(msg): print(f"⚠️  {msg}")

# --- 映射：模型关系类型 -> EA connector type / stereotype ---
CONNECTOR_TYPE_MAP = {
    # sysml type -> (eaConnectorType, stereotype)
    "composition": ("Association", "composition"),
    "aggregation": ("Association", "aggregation"),
    "association": ("Association", "association"),
    "dependency": ("Dependency", "dependency"),
    "generalization": ("Generalization", "generalization"),
    # requirements
    "deriveReqt": ("RequirementConnector", "deriveReqt"),
    "containReqt": ("RequirementConnector", "containReqt"),
    "satisfy": ("RequirementConnector", "satisfy"),
    "verify": ("RequirementConnector", "verify"),
    "trace": ("Trace", "trace"),
}

def safe_get(d, k, default=None):
    return d.get(k) if isinstance(d, dict) else default

# ---------------- common: layout & view ----------------
def create_diagram_and_layout(repository, target_package, diagram_name, diagram_type, created_elements_by_id: Dict[str, object]):
    """
    Add all elements to a new diagram and attempt LayoutDiagramEx.
    created_elements_by_id: dict keyed by element id (B1/REQ-01) -> EA Element object
    """
    try:
        project_interface = repository.GetProjectInterface()
        new_diagram = target_package.Diagrams.AddNew(diagram_name, diagram_type)
        new_diagram.Update()
        print_info(f"创建图：{diagram_name} (type={diagram_type})")

        # add DiagramObjects: place elements in grid
        position_counter = 0
        for elem_id, elem in created_elements_by_id.items():
            left = (position_counter % 5) * 200
            top = (position_counter // 5) * 120
            pos_string = f"l={left};r={left+150};t={top};b={top+80};"
            try:
                diaobj = new_diagram.DiagramObjects.AddNew(pos_string, "")
                diaobj.ElementID = elem.ElementID
                diaobj.Update()
            except Exception as e:
                print_warn(f"添加元素视图失败 for {elem_id}: {e}")
            position_counter += 1

        new_diagram.DiagramObjects.Refresh()
        try:
            project_interface.LayoutDiagramEx(new_diagram.DiagramGUID, 0, 4, 20, 20, 1)
        except Exception as e:
            print_warn(f"自动布局失败: {e}")

        try:
            repository.ShowInProjectView(new_diagram)
        except Exception as e:
            print_warn(f"显示图失败: {e}")

        print_success("图创建与布局完成")
        return new_diagram
    except Exception as e:
        print_error(f"create_diagram_and_layout 出错: {e}")
        traceback.print_exc()
        return None

# ---------------- BDD ----------------
def create_bdd_in_ea(model_data: dict, repository, package_guid: str, diagram_name: str):
    print("\n" + "="*10 + " 创建 BDD " + "="*10)
    try:
        target_package = repository.GetPackageByGuid(package_guid)
    except Exception as e:
        print_error(f"获取包失败 GUID={package_guid}: {e}")
        return False

    created_elements = {}  # key: element id (如 B1) -> EA Element
    print_info("创建 Block 元素 (按 id 索引)...")
    for elem_def in model_data.get("elements", []):
        eid = elem_def.get("id") or elem_def.get("name")
        ename = elem_def.get("name") or eid
        stereotype = elem_def.get("stereotype", "block")
        if not eid:
            print_warn(f"跳过无 id 的元素: {elem_def}")
            continue
        try:
            new_elem = target_package.Elements.AddNew(ename, "Block")
            new_elem.Stereotype = stereotype
            new_elem.Update()
            created_elements[eid] = new_elem
            print_info(f"  创建元素 {eid} -> '{ename}'")
        except Exception as e:
            print_warn(f"创建元素失败 {eid}: {e}")

    target_package.Elements.Refresh()
    print_success(f"已创建 {len(created_elements)} 个元素")

    # connectors
    print_info("创建连接 (connectors)...")
    for conn_def in model_data.get("connectors", []):
        src_id = conn_def.get("source")
        tgt_id = conn_def.get("target")
        ctype = conn_def.get("type", "association")
        confidence = conn_def.get("confidence")

        src_elem = created_elements.get(src_id)
        tgt_elem = created_elements.get(tgt_id)

        if not src_elem or not tgt_elem:
            print_warn(f"跳过连接 (缺少元素): {src_id} -> {tgt_id}")
            continue

        ea_type, stereotype = CONNECTOR_TYPE_MAP.get(ctype, ("Association", ctype))
        try:
            conn = src_elem.Connectors.AddNew("", ea_type)
            conn.SupplierID = tgt_elem.ElementID
            # set stereotype (for display/search)
            try:
                conn.Stereotype = stereotype
            except Exception:
                pass
            conn.Update()

            # add confidence tagged value if exists
            if confidence is not None:
                try:
                    tv = conn.TaggedValues.AddNew("confidence", "")
                    tv.Value = str(confidence)
                    tv.Update()
                except Exception as e:
                    print_warn(f"写入 TaggedValue 失败: {e}")

            print_info(f"  连接创建: {src_id} -> {tgt_id} ({ctype})")
        except Exception as e:
            print_error(f"创建连接失败 {src_id}->{tgt_id}: {e}")

    print_success("BDD 连接创建完成")
    create_diagram_and_layout(repository, target_package, diagram_name, 'SysML1.5::BlockDefinition', created_elements)
    return True

# ---------------- Requirements ----------------
def create_requirements_diagram_in_ea(model_data: dict, repository, package_guid: str, diagram_name: str):
    print("\n" + "="*10 + " 创建 Requirements 图 " + "="*10)
    try:
        target_package = repository.GetPackageByGuid(package_guid)
    except Exception as e:
        print_error(f"获取包失败 GUID={package_guid}: {e}")
        return False

    created_reqs = {}
    print_info("创建 Requirement 元素 (id->element)...")
    for req_def in model_data.get("requirements", []):
        rid = req_def.get("id")
        text = req_def.get("text", "")
        if not rid:
            print_warn(f"跳过无 id 的需求: {req_def}")
            continue
        try:
            new_req = target_package.Elements.AddNew(rid, "Requirement")
            new_req.Notes = text
            new_req.Update()
            created_reqs[rid] = new_req
            print_info(f"  创建需求 {rid}")
        except Exception as e:
            print_warn(f"创建需求失败 {rid}: {e}")

    target_package.Elements.Refresh()
    print_success(f"创建了 {len(created_reqs)} 个需求元素")

    print_info("创建需求之间的关系")
    for rel_def in model_data.get("relationships", []):
        src = created_reqs.get(rel_def.get("source"))
        tgt = created_reqs.get(rel_def.get("target"))
        rtype = rel_def.get("type", "trace")
        confidence = rel_def.get("confidence")
        if not src or not tgt:
            print_warn(f"跳过关系 (缺少元素): {rel_def}")
            continue
        ea_type, stereotype = CONNECTOR_TYPE_MAP.get(rtype, ("Trace", rtype))
        try:
            conn = src.Connectors.AddNew("", ea_type)
            conn.SupplierID = tgt.ElementID
            try:
                conn.Stereotype = stereotype
            except Exception:
                pass
            conn.Update()
            if confidence is not None:
                try:
                    tv = conn.TaggedValues.AddNew("confidence", "")
                    tv.Value = str(confidence)
                    tv.Update()
                except Exception as e:
                    print_warn(f"写入需求关系 confidence 失败: {e}")
            print_info(f"  需求关系: {rel_def.get('source')} -> {rel_def.get('target')} ({rtype})")
        except Exception as e:
            print_error(f"创建需求关系失败: {e}")

    create_diagram_and_layout(repository, target_package, diagram_name, 'SysML1.5::Requirement', created_reqs)
    return True

# ---------------- Sequence ----------------
def create_sequence_diagram_in_ea(model_data: dict, repository, package_guid: str, diagram_name: str):
    print("\n" + "="*10 + " 创建 Sequence 图 " + "="*10)
    try:
        target_package = repository.GetPackageByGuid(package_guid)
    except Exception as e:
        print_error(f"获取包失败 GUID={package_guid}: {e}")
        return False

    # 1) participants -> create elements (keyed by name)
    created_parts = {}
    print_info("创建参与者元素...")
    for p in model_data.get("participants", []):
        pname = p.get("name")
        ptype = p.get("type", "component")
        if not pname:
            continue
        elem_type = "Actor" if ptype.lower() == "actor" else "Block"
        try:
            new_elem = target_package.Elements.AddNew(pname, elem_type)
            if elem_type == "Block":
                new_elem.Stereotype = "block"
            new_elem.Update()
            created_parts[pname] = new_elem
            print_info(f"  创建参与者: {pname} ({elem_type})")
        except Exception as e:
            print_warn(f"创建参与者失败 {pname}: {e}")

    target_package.Elements.Refresh()
    print_success(f"参与者创建完毕: {len(created_parts)}")

    # 2) create sequence diagram container
    try:
        seq_diagram = target_package.Diagrams.AddNew(diagram_name, 'Sequence')
        seq_diagram.Update()
        target_package.Diagrams.Refresh()
        seq_diagram = repository.GetDiagramByID(seq_diagram.DiagramID)
        print_success(f"序列图 '{diagram_name}' 创建完成")
    except Exception as e:
        print_error(f"创建序列图失败: {e}")
        return False

    # 3) create lifelines (diagram objects) and remember them
    lifeline_objs = {}
    pos_y_top = 50
    pos_y_bottom = 320
    spacing_x = 200
    for idx, (pname, pobj) in enumerate(created_parts.items()):
        pos = f"l={idx*spacing_x};r={(idx*spacing_x)+120};t={pos_y_top};b={pos_y_bottom};"
        try:
            diaobj = seq_diagram.DiagramObjects.AddNew(pos, "")
            diaobj.ElementID = pobj.ElementID
            diaobj.Update()
            lifeline_objs[pname] = diaobj
            print_info(f"  生命线: {pname} (DiaObjID={diaobj.DiagramObjectID})")
        except Exception as e:
            print_warn(f"创建生命线失败 {pname}: {e}")

    seq_diagram.DiagramObjects.Refresh()
    print_success("生命线创建完成")

    # 4) messages: sort by sequence_number (None -> put at end)
    messages = model_data.get("messages", [])
    try:
        messages_sorted = sorted(messages, key=lambda m: (m.get("sequence_number") is None, m.get("sequence_number") or 0))
    except Exception:
        messages_sorted = messages

    print_info("创建消息（连接器 + DiagramLink）...")
    for m in messages_sorted:
        src = m.get("source")
        tgt = m.get("target")
        mname = m.get("name") or ""
        if not src or not tgt or not mname:
            print_warn(f"跳过无效消息: {m}")
            continue

        src_elem = created_parts.get(src)
        tgt_elem = created_parts.get(tgt)
        src_dia = lifeline_objs.get(src)
        tgt_dia = lifeline_objs.get(tgt)

        if not all((src_elem, tgt_elem, src_dia, tgt_dia)):
            missing = []
            if not src_elem: missing.append(f"src_elem:{src}")
            if not tgt_elem: missing.append(f"tgt_elem:{tgt}")
            if not src_dia: missing.append(f"src_dia:{src}")
            if not tgt_dia: missing.append(f"tgt_dia:{tgt}")
            print_warn(f"跳过消息 '{mname}'，缺失: {', '.join(missing)}")
            continue

        try:
            # 先创建连接器（在元素层面）
            conn = src_elem.Connectors.AddNew(mname, "Sequence")
            conn.SupplierID = tgt_elem.ElementID
            conn.Update()
            print_info(f"  创建连接器 {mname}: {src} -> {tgt} (ConnectorID={conn.ConnectorID})")

            # 再把该连接器关联到图表（DiagramLinks）
            link = seq_diagram.DiagramLinks.AddNew("", "SequenceMessage")
            link.ConnectorID = conn.ConnectorID
            link.ClientID = src_dia.DiagramObjectID
            link.SupplierID = tgt_dia.DiagramObjectID
            link.Update()
            print_info(f"    图表链接创建 (DiagramLinkID={link.DiagramLinkID})")
        except Exception as e:
            print_error(f"创建消息失败 {mname}: {e}")
            traceback.print_exc()

    # layout & show
    try:
        repository.GetProjectInterface().LayoutDiagramEx(seq_diagram.DiagramGUID, 0, 4, 20, 20, 1)
    except Exception as e:
        print_warn(f"序列图自动布局失败: {e}")

    try:
        repository.ShowInProjectView(seq_diagram)
    except Exception as e:
        print_warn(f"显示序列图失败: {e}")

    print_success("序列图创建完成")
    return True

# ---------------- 总入口 ----------------
def execute_ea_automation(model_json, package_guid: str):
    """
    model_json: dict 或 JSON 字符串。
    package_guid: EA package GUID 字符串。
    """
    try:
        ea_app = win32com.client.Dispatch("EA.App")
        repository = ea_app.Repository
    except Exception as e:
        print_error(f"连接 EA 失败: {e}")
        return False

    # 解析 JSON
    try:
        if isinstance(model_json, str):
            data = json.loads(model_json)
        else:
            data = model_json
    except Exception as e:
        print_error(f"JSON 解析失败: {e}")
        return False

    diagram_type = data.get("diagram_type")
    if not diagram_type:
        print_error("JSON 缺少 diagram_type 字段")
        return False

    # 自动生成图名
    base_name = "AutoGenerated"
    if diagram_type == "BDD" and data.get("elements"):
        base_name = data["elements"][0].get("name") or data["elements"][0].get("id", base_name)
    elif diagram_type == "Requirements" and data.get("requirements"):
        base_name = data["requirements"][0].get("id", "Requirements")
    elif diagram_type == "Sequence" and data.get("participants"):
        base_name = data["participants"][0].get("name", "Interaction")
    diagram_name = f"{diagram_type}_{base_name}"

    try:
        if diagram_type == "BDD":
            return create_bdd_in_ea(data, repository, package_guid, diagram_name)
        elif diagram_type == "Requirements":
            return create_requirements_diagram_in_ea(data, repository, package_guid, diagram_name)
        elif diagram_type == "Sequence":
            return create_sequence_diagram_in_ea(data, repository, package_guid, diagram_name)
        else:
            print_warn(f"未知 diagram_type: {diagram_type}")
            return False
    except Exception as e:
        print_error(f"EA 自动化失败: {e}")
        traceback.print_exc()
        return False
