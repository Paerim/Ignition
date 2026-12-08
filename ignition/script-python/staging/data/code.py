"""
Staging & Shipping Dashboard - data provider.

Everything lives in memory tags under TAG_ROOT (created on first use, or import
tags/StagingShipping_tags.json):

    Schedule       dataset, one row per truck (plan + actual times, "HH:mm")
    ScheduleDate   date (yyyy-MM-dd) the actual times belong to
    ToleranceMin   +/- minutes still counted as "On time"
    PLC/StagingDone, PLC/ShippingDone, PLC/LoadingDone   sensor pulses from the PLC
    HMI/TruckArrive, HMI/TruckDeparture                  push buttons on the HMI

A rising edge on a PLC/HMI tag stamps the current time on the next truck that
does not have that actual time yet (see onTrigger). Point these tags at the PLC
(OPC) when it is connected; until then they are memory tags you can toggle.

Used by the views under StagingShipping/:
    staging.data.getDashboard()          Smart TV dashboard
    staging.data.stamp(field, rowId)     HMI page buttons
    staging.data.loadPlan() / savePlan() Plan editor
"""
TAG_ROOT = "[default]StagingShipping"
AUTO_NEW_DAY = True       # clear the actual times when the date changes
AUTO_RESET_TRIGGER = True  # write the PLC/HMI bit back to False after it was handled

# Plan fields (editable in the Plan editor) and actual fields (stamped by PLC/HMI)
PLAN_FIELDS = ["truckNo", "customer",
               "stagingStart", "stagingEnd", "shippingStart", "shippingEnd",
               "loadingStart", "loadingEnd", "arrivePlan", "departPlan"]
ACTUAL_FIELDS = ["stagingActual", "shippingActual", "loadingActual", "arriveActual", "departActual"]
COLUMNS = ["id"] + PLAN_FIELDS + ACTUAL_FIELDS

# field -> (plan start, plan end) used to judge the actual time
JUDGE = {
	"stagingActual": ("stagingStart", "stagingEnd"),
	"shippingActual": ("shippingStart", "shippingEnd"),
	"loadingActual": ("loadingStart", "loadingEnd"),
	"arriveActual": ("arrivePlan", "arrivePlan"),
	"departActual": ("departPlan", "departPlan"),
}
# trigger name (tag) -> actual field
TRIGGERS = {
	"StagingDone": "stagingActual",
	"ShippingDone": "shippingActual",
	"LoadingDone": "loadingActual",
	"TruckArrive": "arriveActual",
	"TruckDeparture": "departActual",
}

COLORS = {
	"On time": "#2DB84B",
	"Delay": "#E53935",
	"Advance": "#1E88E5",
	"Waiting": "#B0BEC5",
	"-": "#B0BEC5",
}
ACTUAL_ON = "#FFF200"    # yellow "PLC" box once the time is in
ACTUAL_OFF = "#ECEFF1"

DEFAULT_ROWS = [
	["1", "Truck01", "Toyota", "08:05", "08:10", "08:10", "08:15", "08:15", "08:20", "08:15", "08:20"],
	["2", "Truck02", "Toyota", "09:05", "09:10", "09:10", "09:15", "09:15", "09:20", "09:15", "09:20"],
	["3", "Truck03", "Toyota", "14:05", "14:10", "14:10", "14:15", "14:15", "14:20", "14:15", "14:20"],
]


# ---------------------------------------------------------------- tags
def _path(name):
	return TAG_ROOT + "/" + name


def _triggerScript(name):
	return "\n".join([
		"\tif initialChange or currentValue is None or not currentValue.value:",
		"\t\treturn",
		"\tif previousValue is not None and previousValue.value:",
		"\t\treturn",
		"\tstaging.data.onTrigger('%s', tagPath)" % name,
	])


def tagConfigs():
	"""Tag definitions for system.tag.configure (same as tags/StagingShipping_tags.json)."""
	def mem(name, dataType, value):
		return {"name": name, "tagType": "AtomicTag", "valueSource": "memory",
		        "dataType": dataType, "value": value}

	def trig(name):
		t = mem(name, "Boolean", False)
		t["eventScripts"] = [{"eventid": "valueChanged", "script": _triggerScript(name)}]
		return t

	return [
		mem("Schedule", "DataSet", system.dataset.toDataSet(COLUMNS, [r + ["", "", "", "", ""] for r in DEFAULT_ROWS])),
		mem("ScheduleDate", "String", system.date.format(system.date.now(), "yyyy-MM-dd")),
		mem("ToleranceMin", "Int4", 0),
		{"name": "PLC", "tagType": "Folder", "tags": [trig("StagingDone"), trig("ShippingDone"), trig("LoadingDone")]},
		{"name": "HMI", "tagType": "Folder", "tags": [trig("TruckArrive"), trig("TruckDeparture")]},
	]


def ensureTags():
	"""Creates the tag folder if it does not exist yet. Safe to call repeatedly."""
	if system.tag.exists(_path("Schedule")):
		return False
	provider, folder = TAG_ROOT[1:].split("]", 1)
	system.tag.configure("[%s]" % provider,
	                     [{"name": folder, "tagType": "Folder", "tags": tagConfigs()}], "m")
	return True


# ---------------------------------------------------------------- helpers
def _str(v):
	if v is None:
		return ""
	return unicode(v).strip()


def _min(hhmm):
	"""'08:05' -> 485 minutes, None if empty/invalid."""
	try:
		h, m = _str(hhmm).split(":")
		h, m = int(h), int(m)
		if 0 <= h < 24 and 0 <= m < 60:
			return h * 60 + m
	except:
		pass
	return None


def normTime(v):
	"""Accepts 8:5, 0805, 8.05, 08:05 -> '08:05'. '' stays ''. Returns None if invalid."""
	s = _str(v).replace(".", ":")
	if s == "":
		return ""
	if ":" not in s and s.isdigit() and len(s) in (3, 4):
		s = s[:-2] + ":" + s[-2:]
	m = _min(s)
	if m is None:
		return None
	return "%02d:%02d" % (m // 60, m % 60)


def toPlain(v):
	"""Perspective property wrappers -> plain python dict/list."""
	if v is None or isinstance(v, (basestring, int, long, float, bool)):
		return v
	if hasattr(v, "keys"):
		return dict((str(k), toPlain(v[k])) for k in v.keys())
	try:
		return [toPlain(x) for x in v]
	except TypeError:
		return v


def nowHHmm():
	return system.date.format(system.date.now(), "HH:mm")


def tolerance():
	qv = system.tag.readBlocking([_path("ToleranceMin")])[0]
	try:
		return max(0, int(qv.value))
	except:
		return 0


def judge(row, field, nowMin=None, tol=0):
	"""Status of one actual field: On time / Delay / Advance / Waiting / '-'."""
	ps = _min(row.get(JUDGE[field][0]))
	pe = _min(row.get(JUDGE[field][1]))
	if pe is None:
		pe = ps
	if ps is None:
		return "-"
	a = _min(row.get(field))
	if a is None:
		# not in yet: late once the plan time (+ tolerance) has passed
		if nowMin is not None and nowMin > pe + tol:
			return "Delay"
		return "Waiting"
	if a < ps - tol:
		return "Advance"
	if a > pe + tol:
		return "Delay"
	return "On time"


# ---------------------------------------------------------------- storage
def readRows():
	ensureTags()
	ds = system.tag.readBlocking([_path("Schedule")])[0].value
	rows = []
	if ds is None:
		return rows
	cols = list(ds.getColumnNames())
	for r in range(ds.getRowCount()):
		row = dict((c, _str(ds.getValueAt(r, c)) if c in cols else "") for c in COLUMNS)
		if not row["id"]:
			row["id"] = str(r + 1)
		rows.append(row)
	return rows


def writeRows(rows):
	data = [[_str(r.get(c)) for c in COLUMNS] for r in rows]
	system.tag.writeBlocking([_path("Schedule")], [system.dataset.toDataSet(COLUMNS, data)])


def _rollDay(rows):
	"""Clear the actual times when a new day starts."""
	if not AUTO_NEW_DAY:
		return rows
	today = system.date.format(system.date.now(), "yyyy-MM-dd")
	qv = system.tag.readBlocking([_path("ScheduleDate")])[0]
	if _str(qv.value) == today:
		return rows
	for r in rows:
		for f in ACTUAL_FIELDS:
			r[f] = ""
	writeRows(rows)
	system.tag.writeBlocking([_path("ScheduleDate")], [today])
	return rows


def clearActuals():
	rows = readRows()
	for r in rows:
		for f in ACTUAL_FIELDS:
			r[f] = ""
	writeRows(rows)
	system.tag.writeBlocking([_path("ScheduleDate")], [system.date.format(system.date.now(), "yyyy-MM-dd")])


# ---------------------------------------------------------------- actual times (PLC / HMI)
def _nextRow(rows, field):
	"""Truck the next PLC/HMI pulse belongs to."""
	if field == "departActual":
		for r in rows:  # a truck that arrived and has not left yet
			if r["arriveActual"] and not r["departActual"]:
				return r
	for r in rows:
		if not r[field]:
			return r
	return None


def stamp(field, rowId=None, hhmm=None):
	"""Sets an actual time (now unless hhmm given). rowId None -> next truck waiting for it.
	Returns the truck number stamped, or None."""
	if field not in ACTUAL_FIELDS:
		raise ValueError("unknown field %s" % field)
	rows = _rollDay(readRows())
	if rowId is None:
		row = _nextRow(rows, field)
	else:
		row = ([r for r in rows if r["id"] == _str(rowId)] or [None])[0]
	if row is None:
		return None
	row[field] = normTime(hhmm) if hhmm else nowHHmm()
	writeRows(rows)
	system.util.getLogger("StagingShipping").info("%s %s = %s" % (row["truckNo"], field, row[field]))
	return row["truckNo"]


def clearActual(field, rowId):
	rows = readRows()
	for r in rows:
		if r["id"] == _str(rowId):
			r[field] = ""
	writeRows(rows)


def onTrigger(name, tagPath=None):
	"""Called by the valueChanged script of the PLC/HMI tags on a rising edge."""
	truck = stamp(TRIGGERS[name])
	if AUTO_RESET_TRIGGER and tagPath:
		system.tag.writeAsync([str(tagPath)], [False])
	return truck


# ---------------------------------------------------------------- dashboard
def _window(row, a, b):
	s, e = row.get(a), row.get(b)
	if s and e and s != e:
		return "%s - %s" % (s, e)
	return s or e or "-"


def _actual(row, field):
	v = row.get(field)
	return {"text": v or "--:--", "bg": ACTUAL_ON if v else ACTUAL_OFF,
	        "color": "#1F2D3D" if v else "#90A4AE"}


def getDashboard():
	rows = _rollDay(readRows())
	nowMin = _min(nowHHmm())
	tol = tolerance()
	ship, truck = [], []
	for i, r in enumerate(rows):
		bg = "#FFFFFF" if i % 2 == 0 else "#F4F7FA"
		st, sh, ld = _actual(r, "stagingActual"), _actual(r, "shippingActual"), _actual(r, "loadingActual")
		ship.append({
			"truckNo": r["truckNo"], "customer": r["customer"], "rowBg": bg,
			"stagingPlan": _window(r, "stagingStart", "stagingEnd"),
			"stagingActual": st["text"], "stagingBg": st["bg"], "stagingColor": st["color"],
			"stagingStatus": judge(r, "stagingActual", nowMin, tol),
			"shippingPlan": _window(r, "shippingStart", "shippingEnd"),
			"shippingActual": sh["text"], "shippingBg": sh["bg"], "shippingColor": sh["color"],
			"shippingStatus": judge(r, "shippingActual", nowMin, tol),
			"loadingPlan": _window(r, "loadingStart", "loadingEnd"),
			"loadingActual": ld["text"], "loadingBg": ld["bg"], "loadingColor": ld["color"],
			"loadingStatus": judge(r, "loadingActual", nowMin, tol),
		})
		ar, dp = _actual(r, "arriveActual"), _actual(r, "departActual")
		ars, dps = judge(r, "arriveActual", nowMin, tol), judge(r, "departActual", nowMin, tol)
		truck.append({
			"truckNo": r["truckNo"], "customer": r["customer"], "rowBg": bg,
			"arrivePlan": r["arrivePlan"] or "-", "arriveActual": ar["text"],
			"arriveBg": ar["bg"], "arriveColor": ar["color"],
			"departPlan": r["departPlan"] or "-", "departActual": dp["text"],
			"departBg": dp["bg"], "departColor": dp["color"],
			"arriveStatus": ars, "arriveStatusBg": COLORS[ars],
			"arrivePending": not r["arriveActual"],
			"departStatus": dps, "departStatusBg": COLORS[dps],
			"departPending": not r["departActual"],
		})
	# one status per truck: departure once it has left (or is late leaving), else arrival
	counts = {}
	for t in truck:
		s = t["departStatus"] if (not t["departPending"] or t["departStatus"] == "Delay") else t["arriveStatus"]
		counts[s] = counts.get(s, 0) + 1
	return {"shipping": ship, "truck": truck, "tolerance": tol,
	        "summary": {"total": len(rows), "onTime": counts.get("On time", 0),
	                    "delay": counts.get("Delay", 0), "advance": counts.get("Advance", 0)}}


def getHmiRows():
	"""Rows for the HMI page (StagingShipping/HMI)."""
	rows = _rollDay(readRows())
	nowMin = _min(nowHHmm())
	tol = tolerance()
	out = []
	for r in rows:
		ars, dps = judge(r, "arriveActual", nowMin, tol), judge(r, "departActual", nowMin, tol)
		out.append({"rowId": r["id"], "truckNo": r["truckNo"], "customer": r["customer"],
		            "arrivePlan": r["arrivePlan"], "arriveActual": r["arriveActual"],
		            "arriveStatus": ars, "arriveStatusBg": COLORS[ars],
		            "departPlan": r["departPlan"], "departActual": r["departActual"],
		            "departStatus": dps, "departStatusBg": COLORS[dps]})
	return out


# ---------------------------------------------------------------- plan editor
def loadPlan():
	return readRows()


def newRow(rows):
	rows = toPlain(rows) or []
	ids = [int(r.get("id")) for r in rows if _str(r.get("id")).isdigit()]
	nid = (max(ids) if ids else 0) + 1
	row = dict((c, "") for c in COLUMNS)
	row["id"] = str(nid)
	row["truckNo"] = "Truck%02d" % (len(rows) + 1)
	if rows:
		row["customer"] = rows[-1].get("customer", "")
	return rows + [row]


def savePlan(rows):
	"""Validates and saves the plan fields. Actual times are taken from the tag
	(they may have changed while the editor was open). Returns (ok, message)."""
	rows = toPlain(rows) or []
	errors = []
	clean = []
	for i, r in enumerate(rows):
		row = dict((c, _str(r.get(c))) for c in COLUMNS)
		if not row["truckNo"]:
			errors.append("Row %d: Truck No. is empty" % (i + 1))
		for f in PLAN_FIELDS[2:]:
			t = normTime(row[f])
			if t is None:
				errors.append("Row %d: %s '%s' is not HH:mm" % (i + 1, f, row[f]))
			else:
				row[f] = t
		for a, b in (("stagingStart", "stagingEnd"), ("shippingStart", "shippingEnd"),
		             ("loadingStart", "loadingEnd"), ("arrivePlan", "departPlan")):
			if _min(row[a]) is not None and _min(row[b]) is not None and _min(row[b]) < _min(row[a]):
				errors.append("Row %d: %s is before %s" % (i + 1, b, a))
		clean.append(row)
	if errors:
		return False, "; ".join(errors[:5])
	current = dict((r["id"], r) for r in readRows())
	for row in clean:
		old = current.get(row["id"], {})
		for f in ACTUAL_FIELDS:
			row[f] = old.get(f, "")
	writeRows(clean)
	return True, "Saved %d trucks at %s" % (len(clean), system.date.format(system.date.now(), "HH:mm:ss"))
