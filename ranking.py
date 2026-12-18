"""Explainable baseline ranking with a bounded online logistic preference model."""
from datetime import date
import math

INITIAL_WEIGHTS = (2.0, 2.3, 0.45)
FEATURE_NAMES = ("importance", "deadline urgency", "short duration")


def features(task, today=None):
    today = today or date.today()
    due = task.get("due_date")
    days = (date.fromisoformat(due) - today).days if due else None
    urgency = 0 if days is None else max(0.0, min(1.0, (7-days)/7))
    return ((task["priority"]-1)/2, urgency, 1-min(task["minutes"],120)/120)


def score(task, weights=INITIAL_WEIGHTS, today=None):
    return sum(w*x for w,x in zip(weights, features(task,today)))


def rank(tasks, weights=INITIAL_WEIGHTS, today=None):
    return sorted((t for t in tasks if not t["completed"]),
                  key=lambda t: (-score(t, weights, today), t["id"]))


def learn(weights, chosen, alternative, today=None, rate=0.45):
    """One stochastic gradient step on pairwise logistic loss, with L2 pull to defaults."""
    delta = [a-b for a,b in zip(features(chosen,today),features(alternative,today))]
    margin = sum(w*d for w,d in zip(weights,delta))
    error = 1/(1+math.exp(max(-40,min(40,margin))))
    return tuple(max(0.05,min(5.0,w+rate*(error*d-0.05*(w-base))))
                 for w,d,base in zip(weights,delta,INITIAL_WEIGHTS))


def explanation(task, weights=INITIAL_WEIGHTS, today=None):
    f = features(task,today)
    pairs = sorted(zip(FEATURE_NAMES, (w*x for w,x in zip(weights,f))),
                   key=lambda p:p[1], reverse=True)
    reasons = [name for name,value in pairs if value > 0.15]
    return ", ".join(reasons[:2]) or "available task"
