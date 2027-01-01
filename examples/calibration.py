"""Measure how often Edge Validator calls a strategy with ZERO edge an edge (target: about 5%)."""
import numpy as np
from edge_validator import Trade, validate
def run(gen,N=2000,**k):
    return sum(validate([Trade(float(v)) for v in gen(np.random.default_rng(s))],samples=1000,seed=s,**k).verdict=="EDGE" for s in range(N))/N
print("normal n200",run(lambda r:r.normal(0,.02,200)))
print("fat t3 n200",run(lambda r:r.standard_t(3,200)*.01))
def sk(r):  # trend-like: 25% wins x3, mean 0
    return np.where(r.random(200)<.25,.03,-.01)+r.normal(0,.002,200)
print("skew n200",run(sk))
def ar(r):
    e=r.normal(0,.02,200);x=e.copy()
    for i in range(1,200):x[i]=.3*x[i-1]+e[i]
    return x
print("ar.3 n200",run(ar))
print("best of 20, trials=1", sum(validate([Trade(float(v)) for v in max((np.random.default_rng([s,j]).normal(0,.02,200) for j in range(20)),key=np.mean)],samples=1000).verdict=="EDGE" for s in range(500))/500)
print("best of 20, trials=20", sum(validate([Trade(float(v)) for v in max((np.random.default_rng([s,j]).normal(0,.02,200) for j in range(20)),key=np.mean)],samples=1000,trials=20).verdict=="EDGE" for s in range(500))/500)
