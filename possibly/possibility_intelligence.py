"""State-bound notebook and advisory intelligence; no autonomous evidence mutation."""
from .contract import check,identity,canonical
from .inverse import reconstruct,MODELS
from .guide import model_answer
import os,json
from urllib.parse import urlsplit
def replay(model,ref):
    q=reconstruct(model,ref["observations"],ref["candidate"])
    check(q["solver"]["complete"],"complete search required")
    check(q["state_id"]==ref["state_id"] and q["selected_id"]==ref["candidate_id"],"state or candidate changed")
    return q
def notebook(model,ref,note=""):
    check(isinstance(note,str) and len(note)<=2000,"notebook note bound")
    q=replay(model,ref)
    entry=dict(schema="possibly.notebook.v1",model=model,reference=ref,title=q["title"],origin="synthetic",note=note,selected=q["selected"],count=q["solver"]["admitted_count"],receipt_id=q["receipt_id"],evidence=q["evidence"],limitations=q["limitations"],geometry_digest=identity(json.loads(json.dumps(q["geometry"]),parse_float=str)))
    return {**entry,"entry_id":identity(entry)}
def verify_entry(entry):
    check(type(entry) is dict and len(canonical(entry))<=262144,"invalid notebook entry")
    expected=notebook(entry["model"],entry["reference"],entry["note"])
    check(entry==expected,"notebook replay failed")
    return expected
def recommend(q):
    result=q["solver"]
    if not result["complete"]:return dict(action="complete-search",field=None,reason="The search is incomplete.")
    if not result["admitted_count"]:return dict(action="review-readings",field=None,reason="No candidate satisfies all exact readings; review or undo a reading.")
    if result["admitted_count"]==1:return dict(action="inspect",field=None,reason="One candidate remains within this bounded model.")
    useful=next((m for m in q["measurement_plan"] if m["expected_information_bits"]>0),None)
    if useful:return dict(action="measure",field=useful["field"],reason="This permitted measurement has the greatest expected information in the current finite model.")
    return dict(action="extend-model",field=None,reason="None of the available perfect readings distinguishes the remaining alternatives; a new observation model is needed.")
def context(q):
    r=recommend(q)
    # Numeric model facts are exact strings or integer counts; no unverified prose required.
    return dict(state_id=q["state_id"],candidate_id=q["selected_id"],count=q["solver"]["admitted_count"],origin="synthetic",selected=q["selected"],allowed_action=r["action"],allowed_field=r["field"])
def validate_proposal(q,proposal):
    check(isinstance(proposal,dict) and set(proposal)=={"state_id","candidate_id","count","action","field"},"invalid proposal schema")
    ctx=context(q)
    check(type(proposal["count"]) is int and all(proposal[k]==ctx[k] for k in ("state_id","candidate_id","count")),"model did not reproduce state facts")
    check(proposal["action"]==ctx["allowed_action"] and proposal["field"]==ctx["allowed_field"],"proposal differs from independently verified recommendation")
    return proposal
def advise(model,ref,question,provider="guide"):
    q=replay(model,ref);r=recommend(q);ctx=context(q)
    result=dict(schema="possibly.advice.v1",mode="field-guide",model=None,context=ctx,recommendation=r,answer=f"{q['title']}: {ctx['count']} alternatives remain within this synthetic model. {r['reason']}",limitations=q["limitations"])
    if provider=="nemotron":
        endpoint=os.environ.get("POSSIBLY_GUIDE_URL","")
        # This route is synthetic only; require explicitly configured loopback model.
        if urlsplit(endpoint).hostname not in ("127.0.0.1","::1","localhost") or urlsplit(endpoint).scheme not in ("http","https"):
            return {**result,"provider_status":"local model unavailable; deterministic guide used"}
        try:
            request="Return JSON only with state_id, candidate_id, count, action and field. Copy the first three values from VERIFIED STATE, choose the allowed_action and allowed_field exactly. No prose. Question: "+question
            reply=model_answer(request,ctx,[],[],endpoint,local_only=True,max_tokens=400,structured=True)
            proposal=validate_proposal(q,json.loads(reply["answer"]))
            return {**result,"mode":"model-verified-proposal","model":reply["model"],"proposal":proposal,"provider_status":"Model proposal validated against solver; no reading applied."}
        except (OSError,ValueError,KeyError,TypeError):
            return {**result,"provider_status":"Model unavailable or rejected; deterministic guide used"}
    if provider=="mesh":
        from .mesh_bridge import configured,call
        import uuid
        if not configured():return {**result,"provider_status":"NeuralMesh endpoint not configured; deterministic guide used"}
        try:
            # Fixed synthetic context only. Freeform questions stay local.
            prompt="Compare the possible alternatives under the supplied synthetic evidence and verify the next useful action. Return only JSON keys state_id,candidate_id,count,action,field. Copy exact state facts and allowed action and field. No prose."
            a=call(payload={"clientRequestId":str(uuid.uuid4()),"message":prompt,"mode":"auto","context":json.dumps(ctx),"history":[],"memory":[],"feedback":[],"recordExperience":False})
            return {**result,"mode":"mesh-pending","request_id":a["id"],"provider_status":"Synthetic proposal submitted; not yet verified."}
        except (OSError,ValueError,KeyError,TypeError):return {**result,"provider_status":"NeuralMesh unavailable; deterministic guide used"}
    return result
def mesh_result(model,ref,request_id):
    from .mesh_bridge import status,distributed_proof
    q=replay(model,ref)
    r=status(request_id)
    if r.get("mode")=="mesh":return r
    proposal=validate_proposal(q,json.loads(r["answer"]))
    return dict(mode="mesh-verified-proposal",proposal=proposal,recommendation=recommend(q),distributed_verified=distributed_proof(r),run_id=r.get("run_id"),state_id=q["state_id"])
