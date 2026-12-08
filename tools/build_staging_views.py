#!/usr/bin/env python3
"""
Generates the Perspective views for the Staging & Shipping Dashboard (Smart TV).

    python3 tools/build_staging_views.py

Writes com.inductiveautomation.perspective/views/StagingShipping/..., adds the pages
to page-config and writes tags/StagingShipping_tags.json.
Uses the helpers in tools/build_views.py.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_views import (PERSP, ROOT, P, F, comp, prop, expr, script, label, flex, view,  # noqa: E402
                         write_view, write_resource)

DESIGN_W, DESIGN_H = 1920, 1080

BG = "#0E2A3B"
HEAD = "#0B2230"
PANEL = "#FFFFFF"
FRAME = "#C62828"          # red frame around the two dashboards (as in the requirement picture)
GROUP = "#DCE3EA"
SUB = "#EEF2F6"
INK = "#1F2D3D"
MUTED = "#5B6B7A"
LINE = "#C9D3DC"
STATUS = {"On time": "#2DB84B", "Delay": "#E53935", "Advance": "#1E88E5", "Waiting": "#B0BEC5"}
BTN = "#2E6DB4"

# column weights (header and rows use the same, so they line up)
SHIP_COLS = [("truckNo", 1.2), ("customer", 1.1),
             ("stagingPlan", 1.6), ("stagingActual", 1.15),
             ("shippingPlan", 1.6), ("shippingActual", 1.15),
             ("loadingPlan", 1.6), ("loadingActual", 1.15)]
TRUCK_COLS = [("truckNo", 1.2), ("customer", 1.1),
              ("arrivePlan", 1.0), ("arriveActual", 1.15),
              ("departPlan", 1.0), ("departActual", 1.15),
              ("arriveStatus", 1.35), ("departStatus", 1.35)]
W = dict(SHIP_COLS + TRUCK_COLS)


def col(weight):
    return F("0", weight, 1)


def cell_style(**extra):
    s = {"color": INK, "fontSize": "20px", "textAlign": "center", "justifyContent": "center",
         "borderRight": "1px solid " + LINE, "whiteSpace": "nowrap", "overflow": "hidden"}
    s.update(extra)
    return s


def head_cell(name, text, weight, bg, size="18px", bold=True):
    return label(name, text, cell_style(backgroundColor=bg, fontSize=size,
                                        fontWeight="bold" if bold else "normal"), col(weight))


def chip(name, weight, text_path, bg_path, color_path=None, border_path=None, size="20px"):
    """A rounded box (the yellow 'PLC' box / status chip) centred in its column."""
    pc = {"props.text": prop(text_path), "props.style.backgroundColor": prop(bg_path)}
    if color_path:
        pc["props.style.color"] = prop(color_path)
    if border_path:
        pc["props.style.border"] = expr("concat('3px solid ', {%s})" % border_path)
    box = label("Box", "", {"fontSize": size, "fontWeight": "bold", "textAlign": "center",
                            "borderRadius": "8px", "border": "1px solid #9E9E9E", "color": INK,
                            "padding": "2px 6px", "width": "100%"}, F("auto", 0, 1), pc)
    return flex(name, [box], "row", {"alignItems": "center", "justifyContent": "center",
                                     "padding": "6px 10px", "borderRight": "1px solid " + LINE}, col(weight))


def status_expr(param):
    return "case({view.params.%s}, %s, '#B0BEC5')" % (param, ", ".join("'%s', '%s'" % kv for kv in STATUS.items()))


# ================================================================== row components
def build_shipping_row():
    ch = [
        label("TruckNo", "", cell_style(fontWeight="bold"), col(W["truckNo"]), {"props.text": prop("view.params.truckNo")}),
        label("Customer", "", cell_style(), col(W["customer"]), {"props.text": prop("view.params.customer")}),
    ]
    for g in ("staging", "shipping", "loading"):
        ch.append(label(g.title() + "Plan", "", cell_style(), col(W[g + "Plan"]),
                        {"props.text": prop("view.params.%sPlan" % g)}))
        c = chip(g.title() + "Actual", W[g + "Actual"], "view.params.%sActual" % g, "view.params.%sBg" % g,
                 "view.params.%sColor" % g)
        # border colour = status against the plan window
        c["children"][0]["propConfig"]["props.style.border"] = expr(
            "concat('3px solid ', %s)" % status_expr(g + "Status"))
        ch.append(c)
    root = flex("root", ch, "row", {"borderBottom": "1px solid " + LINE, "alignItems": "stretch"})
    root["propConfig"] = {"props.style.backgroundColor": prop("view.params.rowBg")}
    params = {"truckNo": "Truck01", "customer": "Toyota", "rowBg": "#FFFFFF"}
    for g, pl in (("staging", "08:05 - 08:10"), ("shipping", "08:10 - 08:15"), ("loading", "08:15 - 08:20")):
        params.update({g + "Plan": pl, g + "Actual": "--:--", g + "Bg": "#ECEFF1", g + "Color": "#90A4AE",
                       g + "Status": "Waiting"})
    return view(root, {"width": 900, "height": 66}, params)


def status_chip(name, weight, which):
    box = label("Box", "", {"fontSize": "19px", "fontWeight": "bold", "textAlign": "center", "color": "#FFFFFF",
                            "borderRadius": "8px", "padding": "4px 6px", "width": "100%"}, F("auto", 0, 1), {
        "props.text": prop("view.params.%sStatus" % which),
        "props.style.backgroundColor": prop("view.params.%sStatusBg" % which),
        # a delay that is still waiting for the actual time gets a dashed outline
        "props.style.outline": expr("if({view.params.%sPending} && {view.params.%sStatus} = 'Delay', "
                                    "'3px dashed #B71C1C', 'none')" % (which, which)),
    })
    return flex(name, [box], "row", {"alignItems": "center", "justifyContent": "center", "padding": "6px 10px",
                                     "borderRight": "1px solid " + LINE}, col(weight))


def build_truck_row():
    ch = [
        label("TruckNo", "", cell_style(fontWeight="bold"), col(W["truckNo"]), {"props.text": prop("view.params.truckNo")}),
        label("Customer", "", cell_style(), col(W["customer"]), {"props.text": prop("view.params.customer")}),
        label("ArrivePlan", "", cell_style(), col(W["arrivePlan"]), {"props.text": prop("view.params.arrivePlan")}),
        chip("ArriveActual", W["arriveActual"], "view.params.arriveActual", "view.params.arriveBg", "view.params.arriveColor"),
        label("DepartPlan", "", cell_style(), col(W["departPlan"]), {"props.text": prop("view.params.departPlan")}),
        chip("DepartActual", W["departActual"], "view.params.departActual", "view.params.departBg", "view.params.departColor"),
        status_chip("ArriveStatus", W["arriveStatus"], "arrive"),
        status_chip("DepartStatus", W["departStatus"], "depart"),
    ]
    root = flex("root", ch, "row", {"borderBottom": "1px solid " + LINE, "alignItems": "stretch"})
    root["propConfig"] = {"props.style.backgroundColor": prop("view.params.rowBg")}
    return view(root, {"width": 900, "height": 66}, {
        "truckNo": "Truck01", "customer": "Toyota", "rowBg": "#FFFFFF",
        "arrivePlan": "08:15", "arriveActual": "--:--", "arriveBg": "#ECEFF1", "arriveColor": "#90A4AE",
        "departPlan": "08:20", "departActual": "--:--", "departBg": "#ECEFF1", "departColor": "#90A4AE",
        "arriveStatus": "Waiting", "arriveStatusBg": "#B0BEC5", "arrivePending": True,
        "departStatus": "Waiting", "departStatusBg": "#B0BEC5", "departPending": True})


# ================================================================== dashboard (Smart TV)
def panel_title(title):
    return flex("TitleBar", [
        label("Title", title, {"color": INK, "fontSize": "30px", "fontWeight": "bold", "textAlign": "center"},
              F("auto", 1, 1)),
        label("DateTime", "", {"color": MUTED, "fontSize": "17px", "textAlign": "right", "whiteSpace": "pre",
                               "lineHeight": "1.3", "paddingRight": "14px"}, F("190px"), {
            "props.text": expr("concat('Date : ', dateFormat({view.custom.now}, 'dd/MM/yyyy'), '\\n', "
                               "'Time : ', dateFormat({view.custom.now}, 'HH:mm:ss'))")}),
    ], "row", {"alignItems": "center", "borderBottom": "2px solid " + LINE, "paddingLeft": "190px"}, F("70px"))


def repeater(path, source):
    return comp("ia.display.flex-repeater", "Rows", {
        "path": path, "direction": "column", "instances": [],
        "useDefaultViewWidth": False, "useDefaultViewHeight": True,
        "elementPosition": {"basis": "66px", "grow": 0, "shrink": 0},
        "style": {"overflowY": "auto"},
    }, F("auto", 1, 1), {"props.instances": prop("view.custom.data." + source)})


def legend():
    items = []
    for s, c in STATUS.items():
        items.append(flex("L" + s.replace(" ", ""), [
            flex("Dot", [], "row", {"width": "18px", "height": "18px", "borderRadius": "4px", "backgroundColor": c},
                 F("18px")),
            label("T", s, {"color": INK, "fontSize": "16px", "paddingLeft": "6px"}, F("auto")),
        ], "row", {"alignItems": "center", "marginRight": "22px"}, F("auto")))
    return items


def build_dashboard():
    # ---- Shipping Monitoring
    ship_groups = flex("GroupHead", [
        head_cell("TruckNo", "Truck No.", W["truckNo"], GROUP),
        head_cell("Customer", "Customer", W["customer"], GROUP),
        head_cell("Staging", "Staging", W["stagingPlan"] + W["stagingActual"], GROUP, "20px"),
        head_cell("Shipping", "Shipping", W["shippingPlan"] + W["shippingActual"], GROUP, "20px"),
        head_cell("Loading", "Loading", W["loadingPlan"] + W["loadingActual"], GROUP, "20px"),
    ], "row", {"borderBottom": "1px solid " + LINE}, F("44px"))
    ship_sub = [head_cell("TruckNo", "", W["truckNo"], SUB), head_cell("Customer", "name", W["customer"], SUB, "15px", False)]
    for g in ("staging", "shipping", "loading"):
        ship_sub += [head_cell(g + "P", "Plan", W[g + "Plan"], SUB, "17px"),
                     head_cell(g + "A", "Actual", W[g + "Actual"], SUB, "17px")]
    ship = flex("ShippingMonitoring", [
        panel_title("Shipping Monitoring"),
        ship_groups,
        flex("SubHead", ship_sub, "row", {"borderBottom": "2px solid " + LINE}, F("36px")),
        repeater("StagingShipping/Components/ShippingRow", "shipping"),
        label("Foot", "Actual from PLC sensors #1 / #2 / #3.  Box border = status against the plan window.",
              {"color": MUTED, "fontSize": "15px", "paddingLeft": "12px", "borderTop": "1px solid " + LINE},
              F("40px")),
    ], "column", {"backgroundColor": PANEL, "borderRadius": "6px", "overflow": "hidden"}, P(28, 104, 922, 948, DESIGN_W, DESIGN_H))

    # ---- Truck Monitoring
    truck_groups = flex("GroupHead", [
        head_cell("TruckNo", "Truck No.", W["truckNo"], GROUP),
        head_cell("Customer", "Customer", W["customer"], GROUP),
        head_cell("Arrive", "Truck Arrive", W["arrivePlan"] + W["arriveActual"], GROUP, "20px"),
        head_cell("Depart", "Truck Departure", W["departPlan"] + W["departActual"], GROUP, "20px"),
        head_cell("Status", "Status", W["arriveStatus"] + W["departStatus"], GROUP, "20px"),
    ], "row", {"borderBottom": "1px solid " + LINE}, F("44px"))
    truck_sub = [head_cell("TruckNo", "", W["truckNo"], SUB), head_cell("Customer", "name", W["customer"], SUB, "15px", False),
                 head_cell("AP", "Plan", W["arrivePlan"], SUB, "17px"), head_cell("AA", "Actual", W["arriveActual"], SUB, "17px"),
                 head_cell("DP", "Plan", W["departPlan"], SUB, "17px"), head_cell("DA", "Actual", W["departActual"], SUB, "17px"),
                 head_cell("SA", "Arrive", W["arriveStatus"], SUB, "17px"), head_cell("SD", "Departure", W["departStatus"], SUB, "17px")]
    truck = flex("TruckMonitoring", [
        panel_title("Truck Monitoring"),
        truck_groups,
        flex("SubHead", truck_sub, "row", {"borderBottom": "2px solid " + LINE}, F("36px")),
        repeater("StagingShipping/Components/TruckRow", "truck"),
        flex("Legend", legend() + [
            label("Tol", "", {"color": MUTED, "fontSize": "15px", "textAlign": "right", "paddingRight": "12px"},
                  F("auto", 1, 1), {"props.text": expr(
                      "concat('Arrive / Departure from HMI.  On time = plan ', "
                      "if({view.custom.data.tolerance} > 0, concat('+/- ', toStr({view.custom.data.tolerance}), ' min'), "
                      "'(same minute)'))")}),
        ], "row", {"alignItems": "center", "paddingLeft": "12px", "borderTop": "1px solid " + LINE}, F("40px")),
    ], "column", {"backgroundColor": PANEL, "borderRadius": "6px", "overflow": "hidden"}, P(970, 104, 922, 948, DESIGN_W, DESIGN_H))

    # ---- header: title + clock + summary
    def kpi(name, title, path, color, x):
        return flex(name, [
            label("T", title, {"color": "#FFFFFF", "fontSize": "15px", "textAlign": "center", "opacity": 0.85}, F("22px")),
            label("V", "", {"color": "#FFFFFF", "fontSize": "26px", "fontWeight": "bold", "textAlign": "center"},
                  F("auto", 1, 1), {"props.text": prop("view.custom.data.summary." + path)}),
        ], "column", {"backgroundColor": color, "borderRadius": "6px", "padding": "2px"},
            P(x, 12, 110, 66, DESIGN_W, DESIGN_H))

    ch = [
        flex("Header", [], "row", {"backgroundColor": HEAD}, P(0, 0, 1920, 90, DESIGN_W, DESIGN_H)),
        label("Title", "Staging and Shipping Dashboard",
              {"color": "#FFFFFF", "fontSize": "40px", "fontWeight": "bold", "paddingLeft": "28px"},
              P(0, 10, 760, 70, DESIGN_W, DESIGN_H)),
        kpi("KpiTrucks", "Trucks", "total", "#455A64", 900),
        kpi("KpiOnTime", "On time", "onTime", STATUS["On time"], 1020),
        kpi("KpiDelay", "Delay", "delay", STATUS["Delay"], 1140),
        kpi("KpiAdvance", "Advance", "advance", STATUS["Advance"], 1260),
        label("Clock", "", {"color": "#FFFFFF", "fontSize": "34px", "fontWeight": "bold", "textAlign": "right",
                            "paddingRight": "28px", "whiteSpace": "nowrap"},
              P(1390, 10, 530, 70, DESIGN_W, DESIGN_H),
              {"props.text": expr("dateFormat({view.custom.now}, 'dd/MM/yyyy   HH:mm:ss')")}),
        flex("Frame", [], "row", {"border": "4px solid " + FRAME, "borderRadius": "8px", "pointerEvents": "none"},
             P(14, 96, 1892, 966, DESIGN_W, DESIGN_H)),
        ship,
        truck,
        # small "edit plan" link for the Designer / a PC; hidden on the TV unless hovered
        label("EditPlan", "Edit plan", {"color": "#90A4AE", "fontSize": "13px", "textAlign": "right", "cursor": "pointer",
                                        "paddingRight": "18px", "textDecoration": "underline"},
              P(1700, 1062, 220, 18, DESIGN_W, DESIGN_H),
              events={"dom": {"onClick": script("system.perspective.navigate('/staging/plan')")}}),
    ]
    root = comp("ia.container.coord", "root", {
        "mode": "percent",
        "style": {"backgroundColor": BG, "fontFamily": "Segoe UI, Tahoma, Arial, sans-serif",
                  "classes": ""},
    }, children=ch)
    custom = {"now": None, "data": {}}
    pc = {
        "custom.now": {"persistent": True, "binding": {"type": "expr", "config": {"expression": "now(1000)"}}},
        "custom.data": {"persistent": True, "binding": {
            "type": "expr", "config": {"expression": "now(2000)"},
            "transforms": [{"type": "script", "code": "\treturn staging.data.getDashboard()"}]}},
    }
    return view(root, {"width": DESIGN_W, "height": DESIGN_H}, custom=custom, propConfig=pc)


# ================================================================== HMI page (touch panel / tablet)
def build_hmi_row():
    def btn(name, text, color, call, enabled):
        return comp("ia.input.button", name, {
            "text": text, "style": {"fontSize": "18px", "fontWeight": "bold", "backgroundColor": color,
                                    "borderRadius": "8px", "margin": "6px 4px"}},
            F("0", 1, 1), {"props.enabled": expr(enabled)},
            {"component": {"onActionPerformed": script(call)}})

    def block(which, title):
        return flex(which.title(), [
            label("Plan", "", {"color": MUTED, "fontSize": "16px", "textAlign": "center"}, F("26px"),
                  {"props.text": expr("concat('%s  plan ', {view.params.%sPlan}, '   actual ', "
                                      "if({view.params.%sActual} = '', '--:--', {view.params.%sActual}))"
                                      % (title, which, which, which))}),
            flex("Btns", [
                btn("Stamp", title, BTN,
                    "staging.data.stamp('%sActual', self.view.params.rowId)" % which,
                    "{view.params.%sActual} = ''" % which),
                btn("Clear", "Clear", "#78909C",
                    "staging.data.clearActual('%sActual', self.view.params.rowId)" % which,
                    "{view.params.%sActual} != ''" % which),
            ], "row", {}, F("auto", 1, 1)),
        ], "column", {"borderLeft": "1px solid " + LINE, "padding": "2px 6px"}, F("0", 2, 1))

    def stat(which):
        return label(which.title() + "Status", "", {"color": "#FFFFFF", "fontSize": "17px", "fontWeight": "bold",
                                                    "textAlign": "center", "borderRadius": "8px", "margin": "18px 6px"},
                     F("0", 1, 1), {"props.text": prop("view.params.%sStatus" % which),
                                    "props.style.backgroundColor": prop("view.params.%sStatusBg" % which)})

    root = flex("root", [
        flex("Truck", [
            label("No", "", {"color": INK, "fontSize": "22px", "fontWeight": "bold"}, F("auto", 1, 1),
                  {"props.text": prop("view.params.truckNo")}),
            label("Cust", "", {"color": MUTED, "fontSize": "16px"}, F("auto", 1, 1),
                  {"props.text": prop("view.params.customer")}),
        ], "column", {"justifyContent": "center", "paddingLeft": "12px"}, F("0", 1.2, 1)),
        block("arrive", "Truck Arrive"), stat("arrive"),
        block("depart", "Truck Departure"), stat("depart"),
    ], "row", {"backgroundColor": PANEL, "borderBottom": "1px solid " + LINE})
    v = view(root, {"width": 1000, "height": 96}, {
        "rowId": "1", "truckNo": "Truck01", "customer": "Toyota",
        "arrivePlan": "08:15", "arriveActual": "", "arriveStatus": "Waiting", "arriveStatusBg": "#B0BEC5",
        "departPlan": "08:20", "departActual": "", "departStatus": "Waiting", "departStatusBg": "#B0BEC5"})
    return v


def build_hmi():
    def big(name, text, call):
        return comp("ia.input.button", name, {"text": text, "style": {
            "fontSize": "24px", "fontWeight": "bold", "backgroundColor": BTN, "borderRadius": "10px", "margin": "8px"}},
            F("0", 1, 1), events={"component": {"onActionPerformed": script(call)}})

    root = flex("root", [
        flex("Head", [
            label("Title", "Truck HMI", {"color": "#FFFFFF", "fontSize": "28px", "fontWeight": "bold",
                                         "paddingLeft": "16px"}, F("auto", 1, 1)),
            label("Clock", "", {"color": "#FFFFFF", "fontSize": "22px", "paddingRight": "16px"}, F("auto"),
                  {"props.text": expr("dateFormat(now(1000), 'dd/MM/yyyy HH:mm:ss')")}),
        ], "row", {"backgroundColor": HEAD, "alignItems": "center"}, F("64px")),
        flex("Next", [
            big("NextArrive", "Truck Arrive  (next truck)", "staging.data.stamp('arriveActual')"),
            big("NextDepart", "Truck Departure  (next truck)", "staging.data.stamp('departActual')"),
        ], "row", {"padding": "4px 8px"}, F("96px")),
        label("Hint", "Press the button when the truck arrives / leaves. Actual time = time of the press. "
                      "Use the row buttons to pick a specific truck.",
              {"color": "#CFD8DC", "fontSize": "15px", "paddingLeft": "18px"}, F("28px")),
        comp("ia.display.flex-repeater", "Rows", {
            "path": "StagingShipping/Components/TruckHmiRow", "direction": "column", "instances": [],
            "useDefaultViewWidth": False, "useDefaultViewHeight": True,
            "elementPosition": {"basis": "96px", "grow": 0, "shrink": 0},
            "style": {"overflowY": "auto", "margin": "0 12px 12px 12px", "borderRadius": "6px"},
        }, F("auto", 1, 1), {"props.instances": {"binding": {
            "type": "expr", "config": {"expression": "now(1000)"},
            "transforms": [{"type": "script", "code": "\treturn staging.data.getHmiRows()"}]}}}),
    ], "column", {"backgroundColor": BG, "fontFamily": "Segoe UI, Tahoma, Arial, sans-serif"})
    return view(root, {"width": 1024, "height": 768})


# ================================================================== Plan editor
def table_col(field, title, editable=True, width=110):
    return {"field": field, "visible": True, "editable": editable, "render": "auto", "justify": "center",
            "align": "center", "resizable": True, "sortable": False, "sort": "none", "width": width,
            "strictWidth": False, "style": {"classes": "", "fontSize": "16px"},
            "header": {"title": title, "justify": "center", "align": "center",
                       "style": {"classes": "", "fontSize": "15px", "fontWeight": "bold"}},
            "footer": {"title": "", "justify": "left", "align": "center", "style": {"classes": ""}},
            "boolean": "checkbox", "number": "value", "numberFormat": "0,0.##", "progressBar": {},
            "dateFormat": "MM/DD/YYYY", "toggleSwitch": {"color": {"selected": "", "unselected": ""}},
            "nullFormat": {"includeNullStrings": False, "strict": False, "nullFormatValue": ""},
            "viewPath": "", "viewParams": {}}


def build_plan_editor():
    cols = [table_col("truckNo", "Truck No."), table_col("customer", "Customer", width=130),
            table_col("stagingStart", "Staging start"), table_col("stagingEnd", "Staging end"),
            table_col("shippingStart", "Shipping start"), table_col("shippingEnd", "Shipping end"),
            table_col("loadingStart", "Loading start"), table_col("loadingEnd", "Loading end"),
            table_col("arrivePlan", "Truck Arrive"), table_col("departPlan", "Truck Departure"),
            table_col("stagingActual", "Staging act.", False, 95), table_col("shippingActual", "Shipping act.", False, 95),
            table_col("loadingActual", "Loading act.", False, 95), table_col("arriveActual", "Arrive act.", False, 95),
            table_col("departActual", "Depart act.", False, 95)]

    def btn(name, text, call, color=BTN, enabled=None):
        pc = {"props.enabled": expr(enabled)} if enabled else None
        return comp("ia.input.button", name, {"text": text, "style": {
            "fontSize": "16px", "backgroundColor": color, "borderRadius": "6px", "margin": "0 6px 0 0"}},
            F("auto", 0, 0), pc, {"component": {"onActionPerformed": script(call)}})

    sel = "{../Table.props.selection.selectedRow}"
    move = ("rows = staging.data.toPlain(self.view.custom.rows)\n"
            "i = self.getSibling('Table').props.selection.selectedRow\n"
            "j = i %s 1\n"
            "if i is not None and 0 <= j < len(rows):\n"
            "\trows[i], rows[j] = rows[j], rows[i]\n"
            "\tself.view.custom.rows = rows\n"
            "\tself.getSibling('Table').props.selection.selectedRow = j\n"
            "\tself.view.custom.dirty = True")
    toolbar = flex("Toolbar", [
        btn("Add", "+ Add truck",
            "self.view.custom.rows = staging.data.newRow(self.view.custom.rows)\nself.view.custom.dirty = True"),
        btn("Delete", "Delete selected",
            "rows = staging.data.toPlain(self.view.custom.rows)\n"
            "i = self.getSibling('Table').props.selection.selectedRow\n"
            "if i is not None and 0 <= i < len(rows):\n"
            "\tdel rows[i]\n"
            "\tself.view.custom.rows = rows\n"
            "\tself.getSibling('Table').props.selection.selectedRow = None\n"
            "\tself.view.custom.dirty = True", "#E53935", "%s != null && %s >= 0" % (sel, sel)),
        btn("Up", "Move up", move % "-", "#607D8B", "%s != null && %s > 0" % (sel, sel)),
        btn("Down", "Move down", move % "+", "#607D8B", "%s != null && %s >= 0" % (sel, sel)),
        flex("Spacer", [], "row", {}, F("auto", 1, 1)),
        label("TolL", "On time tolerance (+/- min)", {"color": INK, "fontSize": "15px", "paddingRight": "6px"}, F("auto")),
        comp("ia.input.numeric-entry-field", "Tolerance", {"format": "0", "spinner": {"enabled": True},
                                                          "style": {"fontSize": "16px"}}, F("90px"),
             {"props.value": {"binding": {"type": "tag", "config": {
                 "mode": "direct", "tagPath": "[default]StagingShipping/ToleranceMin", "bidirectional": True}}}}),
        flex("Spacer2", [], "row", {}, F("20px")),
        btn("Reload", "Reload", "self.view.custom.rows = staging.data.loadPlan()\n"
                                "self.view.custom.dirty = False\nself.view.custom.message = 'Reloaded'", "#607D8B"),
        btn("ClearAct", "Clear actual times", "staging.data.clearActuals()\n"
                                              "self.view.custom.rows = staging.data.loadPlan()\n"
                                              "self.view.custom.message = 'Actual times cleared'", "#F28C28"),
        btn("Save", "Save plan",
            "ok, msg = staging.data.savePlan(self.view.custom.rows)\n"
            "self.view.custom.message = msg\n"
            "if ok:\n"
            "\tself.view.custom.rows = staging.data.loadPlan()\n"
            "\tself.view.custom.dirty = False", "#2DB84B"),
    ], "row", {"alignItems": "center", "padding": "8px 12px", "backgroundColor": "#F4F6F8",
               "borderBottom": "1px solid " + LINE}, F("56px"))

    table = comp("ia.display.table", "Table", {
        "data": [], "columns": cols, "virtualized": False, "pager": {"top": False, "bottom": False},
        "selection": {"mode": "single", "enableRowSelection": True, "enableColumnSelection": False,
                      "selectedRow": None, "selectedColumn": None, "data": []},
        "rows": {"height": 42, "striped": {"enabled": True, "color": {"odd": "#F7F9FB", "even": "#FFFFFF"}}},
        "headerStyle": {"backgroundColor": GROUP, "fontSize": "15px"},
        "style": {"fontSize": "16px"},
    }, F("auto", 1, 1), {"props.data": prop("view.custom.rows")},
        {"component": {"onEditCellCommit": script(
            "v = event.value\n"
            "if event.column not in ('truckNo', 'customer'):\n"
            "\tt = staging.data.normTime(v)\n"
            "\tif t is None:\n"
            "\t\tself.view.custom.message = \"'%s' is not a time (HH:mm)\" % v\n"
            "\t\treturn\n"
            "\tv = t\n"
            "self.view.custom.rows[event.row][event.column] = v\n"
            "self.view.custom.dirty = True")}})

    root = flex("root", [
        flex("Head", [
            label("Title", "Staging & Shipping  -  Plan", {"color": "#FFFFFF", "fontSize": "26px", "fontWeight": "bold",
                                                           "paddingLeft": "16px"}, F("auto", 1, 1)),
            label("Back", "Open dashboard", {"color": "#FFFFFF", "fontSize": "15px", "cursor": "pointer",
                                             "textDecoration": "underline", "paddingRight": "16px"}, F("auto"),
                  events={"dom": {"onClick": script("system.perspective.navigate('/staging')")}}),
        ], "row", {"backgroundColor": HEAD, "alignItems": "center"}, F("60px")),
        toolbar,
        label("Help", "Double-click a cell to edit. Times as HH:mm (0805 or 8.05 is also accepted). "
                      "Actual columns come from the PLC / HMI and are not edited here.",
              {"color": MUTED, "fontSize": "14px", "padding": "6px 14px"}, F("30px")),
        table,
        flex("Status", [
            label("Msg", "", {"fontSize": "15px", "paddingLeft": "14px"}, F("auto", 1, 1), {
                "props.text": prop("view.custom.message"),
                "props.style.color": expr("if(indexOf({view.custom.message}, 'not') >= 0 || "
                                          "indexOf({view.custom.message}, 'empty') >= 0 || "
                                          "indexOf({view.custom.message}, 'before') >= 0, '#E53935', '%s')" % INK)}),
            label("Dirty", "Unsaved changes", {"color": "#F28C28", "fontSize": "15px", "fontWeight": "bold",
                                               "paddingRight": "14px"}, F("auto"),
                  {"meta.visible": prop("view.custom.dirty")}),
        ], "row", {"alignItems": "center", "borderTop": "1px solid " + LINE}, F("36px")),
    ], "column", {"backgroundColor": PANEL, "fontFamily": "Segoe UI, Tahoma, Arial, sans-serif"})
    events = {"system": {"onStartup": script("self.custom.rows = staging.data.loadPlan()")}}
    return view(root, {"width": 1600, "height": 800}, custom={"rows": [], "dirty": False, "message": ""},
                propConfig={"custom.rows": {"persistent": True}, "custom.dirty": {"persistent": True},
                            "custom.message": {"persistent": True}}, events=events)


# ================================================================== tags + page config
def trigger_script(name):
    return "\n".join([
        "\tif initialChange or currentValue is None or not currentValue.value:",
        "\t\treturn",
        "\tif previousValue is not None and previousValue.value:",
        "\t\treturn",
        "\tstaging.data.onTrigger('%s', tagPath)" % name,
    ])


def write_tags():
    cols = ["id", "truckNo", "customer", "stagingStart", "stagingEnd", "shippingStart", "shippingEnd",
            "loadingStart", "loadingEnd", "arrivePlan", "departPlan",
            "stagingActual", "shippingActual", "loadingActual", "arriveActual", "departActual"]
    rows = [["1", "Truck01", "Toyota", "08:05", "08:10", "08:10", "08:15", "08:15", "08:20", "08:15", "08:20"],
            ["2", "Truck02", "Toyota", "09:05", "09:10", "09:10", "09:15", "09:15", "09:20", "09:15", "09:20"],
            ["3", "Truck03", "Toyota", "14:05", "14:10", "14:10", "14:15", "14:15", "14:20", "14:15", "14:20"]]

    def mem(name, dt, value):
        return {"name": name, "tagType": "AtomicTag", "valueSource": "memory", "dataType": dt, "value": value}

    def trig(name, doc):
        t = mem(name, "Boolean", False)
        t["documentation"] = doc
        t["eventScripts"] = [{"eventid": "valueChanged", "script": trigger_script(name)}]
        return t

    tags = {"name": "StagingShipping", "tagType": "Folder", "tags": [
        mem("Schedule", "DataSet", {"columns": [{"name": c, "type": "java.lang.String"} for c in cols],
                                    "rows": [r + [""] * 5 for r in rows]}),
        mem("ScheduleDate", "String", ""),
        mem("ToleranceMin", "Int4", 0),
        {"name": "PLC", "tagType": "Folder", "tags": [
            trig("StagingDone", "Sensor #1 - pallet staged. Rising edge stamps Staging actual."),
            trig("ShippingDone", "Sensor #2 - pallet shipped. Rising edge stamps Shipping actual."),
            trig("LoadingDone", "Sensor #3 - pallet loaded. Rising edge stamps Loading actual."),
        ]},
        {"name": "HMI", "tagType": "Folder", "tags": [
            trig("TruckArrive", "HMI push button Truck Arrive. Rising edge stamps Truck Arrive actual."),
            trig("TruckDeparture", "HMI push button Truck Departure. Rising edge stamps Truck Departure actual."),
        ]},
    ]}
    d = os.path.join(ROOT, "tags")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "StagingShipping_tags.json"), "w") as f:
        json.dump(tags, f, indent=2)


def update_page_config():
    d = os.path.join(PERSP, "page-config")
    path = os.path.join(d, "config.json")
    cfg = {"pages": {}, "sharedDocks": {}}
    if os.path.exists(path):
        with open(path) as f:
            cfg = json.load(f)
    cfg["pages"].update({
        "/staging": {"title": "Staging and Shipping", "viewPath": "StagingShipping/Dashboard"},
        "/staging/hmi": {"title": "Truck HMI", "viewPath": "StagingShipping/HMI"},
        "/staging/plan": {"title": "Staging Plan", "viewPath": "StagingShipping/PlanEditor"},
    })
    with open(path, "w") as f:
        json.dump(cfg, f, indent=2)
    write_resource(d, "config.json")


if __name__ == "__main__":
    write_view("StagingShipping/Dashboard", build_dashboard())
    write_view("StagingShipping/Components/ShippingRow", build_shipping_row())
    write_view("StagingShipping/Components/TruckRow", build_truck_row())
    write_view("StagingShipping/Components/TruckHmiRow", build_hmi_row())
    write_view("StagingShipping/HMI", build_hmi())
    write_view("StagingShipping/PlanEditor", build_plan_editor())
    write_tags()
    update_page_config()
    print("staging views written to", os.path.normpath(PERSP))
