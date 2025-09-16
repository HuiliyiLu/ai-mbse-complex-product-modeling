# src/schemas.py
REQUIREMENTS_SCHEMA = {
  "type":"object",
  "required":["diagram_type","requirements"],
  "properties":{
    "diagram_type":{"type":"string","enum":["Requirements"]},
    "requirements":{
      "type":"array",
      "items":{"type":"object","required":["id","text"], "properties":{"id":{"type":"string"},"text":{"type":"string"}}}
    },
    "relationships":{
      "type":"array",
      "items":{"type":"object","required":["source","target","type"], "properties":{
        "source":{"type":"string"},"target":{"type":"string"},"type":{"type":"string"},"confidence":{"type":"number"}
      }}
    }
  }
}

BDD_SCHEMA = {
  "type":"object","required":["diagram_type","elements"],
  "properties":{
    "diagram_type":{"type":"string","enum":["BDD"]},
    "elements":{"type":"array","items":{"type":"object","required":["id","name","stereotype"]}},
    "connectors":{"type":"array","items":{"type":"object","required":["source","target","type"], "properties":{"name":{"type":"string"}}}}
  }
}

SEQUENCE_SCHEMA = {
  "type":"object","required":["diagram_type","participants","messages"],
  "properties":{
    "diagram_type":{"type":"string","enum":["Sequence"]},
    "participants":{"type":"array","items":{"type":"object","required":["name","type"]}},
    "messages":{"type":"array","items":{"type":"object","required":["sequence_number","source","target","name","message_type"], "properties":{
      "sequence_number":{"type":"integer","minimum":1},
      "message_type":{"type":"string","enum":["sync","async","reply"]},
      "duration_ms":{"type":"number"}
    }}}
  }
}
