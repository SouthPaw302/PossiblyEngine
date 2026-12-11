"""Real Nemotron CPU smoke or one requested development-guide conversation."""
import json, os, pathlib, time
from possibly.game import mission
from possibly.guide import answer

def main():
    payload=json.loads(os.environ.get("GUIDE_PAYLOAD") or "{}")
    if payload:
        if payload.get("mission")=="universe":
            context=payload["universe_context"]
            state={"mission":"universe","title":"Stellar exploration","domain":"stellar","count":int(context["count"]),"clues":[],"status":"exploration","universe_context":context}
        else:state=mission(payload["mission"],int(payload["count"]))
        result=answer(payload["question"],state,payload.get("history",[]),allow_runner=False)
    else:
        state=mission("lost-star",1)
        question="How many stars remain after my first reading? Are these real stars?"
        t=time.monotonic()
        result=answer(question,state,allow_runner=False)
        result["elapsed_seconds"]=round(time.monotonic()-t,3)
        result["expected_remaining"]=state["count"]
        if str(state["count"]) not in result["answer"] and "two" not in result["answer"].lower():
            raise RuntimeError("Guide failed the grounded count check: "+result["answer"])
    assert result["mode"]=="model" and result["answer"].strip()
    pathlib.Path("guide-result.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("PASS_NEMOTRON_CPU_GUIDE",json.dumps(result))
if __name__=="__main__":main()
