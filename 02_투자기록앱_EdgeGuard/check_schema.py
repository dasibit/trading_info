import sqlite3, sys
db = sqlite3.connect(":memory:", isolation_level=None)
db.execute("PRAGMA foreign_keys=ON"); db.execute("PRAGMA recursive_triggers=ON")
db.executescript(open("/home/claude/schema.sql", encoding="utf-8").read())
bad = 0
def ok(name, sql, p=()):
    global bad
    try: db.execute(sql, p); print("PASS", name)
    except sqlite3.Error as e: bad += 1; print("FAIL", name, e)
def no(name, sql, p=()):
    global bad
    try: db.execute(sql, p); bad += 1; print("FAIL(allowed)", name)
    except sqlite3.Error as e: print("PASS blocked:", name, "->", e)
T="2026-12-24T01:00:00Z"; T2="2026-12-24T02:00:00Z"; L="2026-12-24T15:00:00Z"
lim="INSERT INTO limit_versions(daily_loss_amount,daily_loss_pct,max_consecutive_losses,effective_from,created_at) VALUES(?,?,?,?,?)"
ok("limit", lim, ("900000",2,3,T,T))
ok("loosen w/o session", lim, ("1000000",2,3,T,T))
ok("preflight","INSERT INTO preflight_checks VALUES(1,7,2,'calm','go','[]',?)",(T,))
ok("session","INSERT INTO sessions(id,preflight_id,trading_date,start_equity,started_at,locked_until) VALUES(1,1,'2026-12-24','50000000',?,?)",(T,L))
no("loosen in lock", lim, ("2000000",2,3,T2,T2))
no("mixed tighten+loosen", lim, ("500000",2,5,T2,T2))
ok("tighten in lock", lim, ("500000",1,2,T2,T2))
no("undo tighten", lim, ("1000000",2,3,T2,T2))
ok("loosen scheduled at unlock", lim, ("2000000",2,3,L,T2))
no("shorten lock","UPDATE sessions SET locked_until=? WHERE id=1",(T2,))
ok("end session","UPDATE sessions SET ended_at=?,end_reason='manual' WHERE id=1",(T2,))
no("loosen after ending session", lim, ("2000000",2,3,T2,T2))
h="INSERT INTO hypotheses(id,symbol,thesis,fail_reason_1,fail_reason_2,invalidation,created_at) VALUES(1,'X',?,?,?,?,?)"
no("empty reason",h,("t","a"," ","s",T)); no("same reasons",h,("t","a","a","s",T))
ok("hypothesis",h,("t","a","b","s",T))
no("edit hyp","UPDATE hypotheses SET thesis='z'"); no("del hyp","DELETE FROM hypotheses")
no("REPLACE hyp",h.replace("INSERT","INSERT OR REPLACE"),("z","a","b","s",T))
ok("comment","INSERT INTO hypothesis_comments(hypothesis_id,body,created_at) VALUES(1,'c',?)",(T,))
db.execute("INSERT INTO rules VALUES(1,NULL,'r',NULL)")
exp={1:("100",1,"normal_profit"),2:("-100",1,"normal_cost"),3:("-100",0,"mistake"),4:("100",0,"lucky_mistake"),5:("100",None,"unreviewed"),6:("0",1,"normal_cost"),7:("100","auto1","unreviewed"),8:("100","auto0","lucky_mistake")}
for i,(p,c,_) in exp.items():
    db.execute("INSERT INTO trades(id,symbol,side,currency,net_pnl,opened_at,closed_at) VALUES(?,'X','long','KRW',?,?,?)",(i,p,T,T2))
    if c in (0,1) : db.execute("INSERT INTO trade_rule_checks(trade_id,rule_id,passed,created_at) VALUES(?,1,?,?)",(i,c,T))
    elif c: db.execute("INSERT INTO trade_rule_checks(trade_id,auto_code,passed,created_at) VALUES(?,'no_preflight',?,?)",(i,int(c[-1]),T))
got=dict(db.execute("SELECT * FROM v_trade_quadrant"))
for i,(_,_,q) in exp.items():
    if got[i]!=q: bad+=1
    print("PASS" if got[i]==q else "FAIL","quadrant",i,got[i])
no("edit check","UPDATE trade_rule_checks SET passed=1")
no("REPLACE check","INSERT OR REPLACE INTO trade_rule_checks(trade_id,rule_id,passed,created_at) VALUES(4,1,1,?)",(T,))
print("tables",db.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0],"sqlite",sqlite3.sqlite_version,"python",sys.version.split()[0],"failures",bad)
