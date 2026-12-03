"""Run synthetic converter preflights one at a time without altering customer traffic."""
import logging

def run_serial_preflights(probes):
    log = logging.getLogger("gunicorn.error")
    for name, check in probes:
        log.info("CONVERTER_PREFLIGHT_START %s", name)
        try:
            check()
        except Exception as exc:
            log.warning("CONVERTER_PREFLIGHT_EXCEPTION %s %s", name, type(exc).__name__)
        finally:
            log.info("CONVERTER_PREFLIGHT_FINISH %s", name)


# Full-document checks are deliberately requested in bounded batches. The
# default startup smoke check is NOT a full-bank publication approval.
import json
import inspect
import os

def select_kp2027_probes(subjects, raw_plan=""):
    plan=json.loads(raw_plan) if raw_plan else {}
    if not isinstance(plan,dict) or set(plan)-set(subjects):
        raise ValueError("Invalid preflight subjects")
    result=[]
    for name, numbers in plan.items():
        module=subjects[name]
        if (not isinstance(numbers,list) or not 1<=len(numbers)<=24
                or any(type(n) is not int or n not in module.APPROVED for n in numbers)
                or len(set(numbers))!=len(numbers)):
            raise ValueError("Invalid preflight lesson list")
        result.append((name,tuple(sorted(numbers)),"batch"))
    for name,module in subjects.items():
        if name in plan:
            continue
        active=sorted(n for n in module.APPROVED if module.released(n))
        sample=tuple(sorted(set([active[0],active[-1]]))) if active else ()
        if sample:
            result.append((name,sample,"smoke"))
    return result

def make_kp2027_probes(subjects, raw_plan=""):
    from web import rpt_word_master_remote
    log=logging.getLogger("gunicorn.error")
    try:
        selected=select_kp2027_probes(subjects,raw_plan)
    except (TypeError,ValueError):
        log.warning("KP2027_PREFLIGHT_PLAN_INVALID; using smoke only")
        selected=select_kp2027_probes(subjects)
    fields={
        "pi":("١ امانه","ببراڤ موريد ممرلوکن بيمبيڠن سوسولن."),
        "arabic":("١ أمانة","يحتاج بعض التلاميذ إلى مزيد من التدريب."),
    }
    def check(name,numbers,kind):
        module=subjects[name]
        classroom,reflection=fields.get(name,("1 QA","Synthetic QA reflection."))
        teacher={"teacher_class":classroom,"teacher_date":"2027-01-04",
                 "teacher_start":"08:00","teacher_end":"09:00","teacher_students":"25",
                 "reflection_mode":"manual","reflection":reflection}
        label="KP2027_"+name.upper()+"_Y1"
        kwargs={"converter_timeout":60} if "converter_timeout" in inspect.signature(module.render_pair).parameters else {}
        try:
            rpt_word_master_remote.warmup()
            for n in numbers:
                module.render_pair(n,teacher,**kwargs)
                log.info("%s_PILOT_PASS %03d mode=%s",label,n,kind)
            log.info("%s_PREFLIGHT_VERIFIED mode=%s count=%d lessons=%s; synthetic only",
                     label,kind,len(numbers),",".join(map(str,numbers)))
        except Exception as exc:
            log.warning("%s_PILOT_PENDING %s mode=%s",label,type(exc).__name__,kind)
    return [(name,lambda name=name,numbers=numbers,kind=kind:check(name,numbers,kind))
            for name,numbers,kind in selected]
