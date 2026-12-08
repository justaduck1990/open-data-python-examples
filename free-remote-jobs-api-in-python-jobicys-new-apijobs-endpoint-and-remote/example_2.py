# Free Remote Jobs API in Python: Jobicy's New /api/jobs Endpoint and Remote OK
# Full write-up: https://dev.to/justaduck_246c07523b5cd0d/free-remote-jobs-api-in-python-jobicys-new-apijobs-endpoint-and-remote-ok-2fhm

from remote_jobs import get_json, fix_mojibake

jobs = get_json("https://remoteok.com/api")[1:]
broken = [j for j in jobs if fix_mojibake(j["description"]) != j["description"]]
print(f"{len(broken)} of {len(jobs)} descriptions needed fixing")
s = next(j["description"] for j in broken if "CancÃºn" in j["description"])
print("before:", s[s.find("CancÃºn"):][:7], "| after:", fix_mojibake(s)[fix_mojibake(s).find("Cancún"):][:6])
