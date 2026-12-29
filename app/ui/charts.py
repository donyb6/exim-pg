import pandas as pd
import streamlit as st
import tomllib
from pathlib import Path


def _vals(v):
    return v.tolist() if hasattr(v, "tolist") else list(v)


def _legend(show):
    return {
        "show": show,
        "bottom": 0,
        "icon": "circle",
        "itemWidth": 8,
        "itemHeight": 8,
        "itemGap": 18,
    }


def _title(text):
    return {"text": text or "", "textStyle": {"fontSize": 14}}


def _render(opt, title, height, key):
    with st.container(border=True):
        st.echarts_chart(opt, height=height, key=key, alt=title)


def _cartesian(kind, categories, series, x_label, title, height, key, stacked=False, area=False, horizontal=False):
    data = {x_label: [str(c) for c in categories]}
    for name, values in series.items():
        data[name] = _vals(values)
    df = pd.DataFrame(data)
    n = len(series)
    legend = n > 1
    cat = {"type": "category", "inverse": True} if horizontal else {"type": "category"}
    val = {"type": "value", "axisLabel": {"formatter": "compact"}}
    spec = {"type": kind}
    if kind == "line":
        spec["smooth"] = True
    if area:
        spec["areaStyle"] = {"opacity": 0.35}
    if stacked:
        spec["stack"] = "total"
    opt = {
        "title": _title(title),
        "tooltip": {"trigger": "axis", "valueFormatter": "localized"},
        "legend": _legend(legend),
        "grid": {"left": 12, "right": 12, "top": 48, "bottom": 44 if legend else 12, "containLabel": True},
        "dataset": {"source": df},
        "xAxis": val if horizontal else cat,
        "yAxis": cat if horizontal else val,
        "series": [dict(spec) for _ in range(n)],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)


def line(categories, series, title=None, x_label="Fiscal year", height=340, key=None):
    _cartesian("line", categories, series, x_label, title, height, key)


def area(categories, series, title=None, x_label="Fiscal year", stacked=False, height=340, key=None):
    _cartesian("line", categories, series, x_label, title, height, key, stacked=stacked, area=True)
    

def bar(categories, series, title=None, x_label="Fiscal year", stacked=False, horizontal=False, height=340, key=None):
    _cartesian("bar", categories, series, x_label, title, height, key, stacked=stacked, horizontal=horizontal)


def donut(labels, values, title=None, center=None, sub=None, label="Program", value_label="Value", min_angle=8, show_pct=False, height=340, key=None):
    df = pd.DataFrame({label: [str(x) for x in labels], value_label: _vals(values)})
    titles = [_title(title)]
    if center:
        titles.append({
            "text": center,
            "subtext": sub or "",
            "left": "center",
            "top": int(height * 0.52) - 26,
            "textStyle": {"fontSize": 22, "fontWeight": "bold"},
            "subtextStyle": {"fontSize": 12},
        })
    opt = {
        "title": titles,
        "tooltip": {"trigger": "item", "valueFormatter": "localized"},
        "legend": _legend(True),
        "dataset": {"source": df},
        "series": [{
            "type": "pie",
            "encode": {"itemName": label, "value": value_label},
            "radius": ["44%", "62%"] if show_pct else ["48%", "66%"],
            "center": ["50%", "50%"] if show_pct else ["50%", "52%"],
            "padAngle": 2,
            "minAngle": min_angle,
            "avoidLabelOverlap": True,
            "itemStyle": {"borderRadius": 8},
            "label": {"show": show_pct, "formatter": "{d}%"},
            "labelLine": {"show": show_pct, "length": 8, "length2": 6},
            "emphasis": {"label": {"show": False}},
        }],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)
    

def treemap(labels, values, title=None, height=460, key=None):
    data = [{"name": str(n), "value": float(v)} for n, v in zip(labels, values)]
    opt = {
        "title": _title(title),
        "tooltip": {"valueFormatter": "localized"},
        "series": [{
            "type": "treemap",
            "data": data,
            "top": 48,
            "left": 8,
            "right": 8,
            "bottom": 8,
            "roam": False,
            "nodeClick": False,
            "breadcrumb": {"show": False},
            "label": {"show": True, "formatter": "{b}"},
            "itemStyle": {"borderRadius": 6, "gapWidth": 3},
        }],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)
    

CONFIG = Path(__file__).resolve().parents[2] / ".streamlit" / "config.toml"


def _primary():
    try:
        mode = st.context.theme.type or "light"
    except Exception:
        mode = "light"
    try:
        return tomllib.loads(CONFIG.read_text(encoding="utf-8"))["theme"][mode]["primaryColor"]
    except Exception:
        return "#7c3aed"


def funnel(labels, values, title=None, height=340, key=None):
    df = pd.DataFrame({"Stage": [str(x) for x in labels], "Amount ($M)": _vals(values)})
    opt = {
        "title": _title(title),
        "tooltip": {"trigger": "item", "valueFormatter": "localized"},
        "legend": _legend(True),
        "dataset": {"source": df},
        "series": [{
            "type": "funnel",
            "encode": {"itemName": "Stage", "value": "Amount ($M)"},
            "sort": "descending",
            "left": "10%",
            "width": "80%",
            "top": 48,
            "bottom": 56,
            "gap": 4,
            "label": {"show": True, "position": "inside", "formatter": "{b}"},
            "itemStyle": {"borderRadius": 6},
        }],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)
    

def waterfall(start_label, start, steps, end_label, end, title=None, height=340, key=None):
    rows = [{"Step": start_label, "Base": 0.0, "Total": start, "Increase": 0.0, "Decrease": 0.0}]
    level = start
    for name, delta in steps.items():
        if delta >= 0:
            rows.append({"Step": name, "Base": level, "Total": 0.0, "Increase": delta, "Decrease": 0.0})
        else:
            rows.append({"Step": name, "Base": level + delta, "Total": 0.0, "Increase": 0.0, "Decrease": -delta})
        level += delta
    rows.append({"Step": end_label, "Base": 0.0, "Total": end, "Increase": 0.0, "Decrease": 0.0})
    df = pd.DataFrame(rows).round(1)
    series = [{
        "name": "Base", "type": "bar", "stack": "bridge", "silent": True,
        "encode": {"x": "Step", "y": "Base"}, "itemStyle": {"color": "transparent"},
        "emphasis": {"disabled": True},
    }]
    colors = {"Total": _primary(), "Increase": "#16a34a", "Decrease": "#dc2626"}
    for name in ("Total", "Increase", "Decrease"):
        series.append({
            "name": name, "type": "bar", "stack": "bridge",
            "encode": {"x": "Step", "y": name}, "itemStyle": {"color": colors[name]},
        })
    opt = {
        "title": _title(title),
        "tooltip": {"trigger": "item", "valueFormatter": "localized"},
        "legend": {**_legend(True), "data": ["Total", "Increase", "Decrease"]},
        "grid": {"left": 12, "right": 12, "top": 48, "bottom": 44, "containLabel": True},
        "dataset": {"source": df},
        "xAxis": {"type": "category", "axisLabel": {"interval": 0, "rotate": 20}},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
        "series": series,
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)


def bubble(df, label, x, y, size, title=None, labels=True, x_log=False, ref_y=None, ref_label="Median", y_suffix="", y_min=None, height=340, key=None):
    d = df[[label, x, y, size]].copy()
    d[label] = d[label].astype(str)
    lo, hi = float(d[size].quantile(0.05)), float(d[size].quantile(0.95))
    series = {
        "type": "scatter",
        "encode": {"x": x, "y": y, "itemName": label},
        "itemStyle": {"opacity": 0.7},
        "label": {"show": labels, "formatter": "{@[0]}", "position": "top"},
    }
    if ref_y is not None:
        series["markLine"] = {
            "silent": False,
            "symbol": "none",
            "lineStyle": {"type": "dashed", "width": 2},
            "emphasis": {"lineStyle": {"width": 4}},
            "label": {"show": True, "position": "insideEndTop", "formatter": f"{ref_label} {{c}}{y_suffix}"},
            "tooltip": {"formatter": f"{ref_label}: {{c}}{y_suffix}"},
            "data": [{"yAxis": round(float(ref_y), 1)}],
        }
    x_axis = {"type": "log" if x_log else "value", "name": x, "nameLocation": "middle", "nameGap": 28}
    if not x_log:
        x_axis["scale"] = True
    y_axis = {
        "type": "value",
        "scale": True,
        "name": y,
        "nameLocation": "middle",
        "nameGap": 52,
        "axisLabel": {"formatter": "{value}" + y_suffix if y_suffix else "compact"},
    }
    if y_min is not None:
        y_axis["min"] = y_min
    opt = {
        "title": _title(title),
        "tooltip": {"trigger": "item", "valueFormatter": "localized"},
        "grid": {"left": 12, "right": 24, "top": 48, "bottom": 40, "containLabel": True},
        "dataset": {"source": d},
        "xAxis": x_axis,
        "yAxis": y_axis,
        "visualMap": {
            "show": False,
            "dimension": 3,
            "min": lo,
            "max": hi if hi > lo else lo + 1,
            "inRange": {"symbolSize": [8, 40]},
        },
        "series": [series],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)


def heatmap(df, x, y, v, title=None, height=340, key=None):
    d = df[[x, y, v]].copy()
    d[x] = d[x].astype(str)
    d[y] = d[y].astype(str)
    opt = {
        "title": _title(title),
        "tooltip": {"trigger": "item", "valueFormatter": "localized"},
        "grid": {"left": 12, "right": 12, "top": 48, "bottom": 12, "containLabel": True},
        "dataset": {"source": d},
        "xAxis": {"type": "category", "data": sorted(d[x].unique())},
        "yAxis": {"type": "category", "data": sorted(d[y].unique())},
        "visualMap": {
            "show": False, "dimension": 2, "min": float(d[v].min()), "max": float(d[v].max()) or 1.0,
            "inRange": {"color": ["rgba(128, 128, 128, 0.12)", _primary()]},
        },
        "series": [{"type": "heatmap", "encode": {"x": x, "y": y, "value": v}, "itemStyle": {"borderRadius": 3}}],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)
    
    
def sankey(links, title=None, chained=False, height=520, key=None):
    if chained:
        names = list(dict.fromkeys(list(links["source"]) + list(links["target"])))
        nodes = [{"name": n} for n in names]
        edges = [{"source": r.source, "target": r.target, "value": float(r.value)} for r in links.itertuples()]
        right_pad = 150
    else:
        left = list(dict.fromkeys(links["source"]))
        right = list(dict.fromkeys(links["target"]))
        nodes = [{"name": n} for n in left] + [{"name": n + "\u200b"} for n in right]
        edges = [{"source": r.source, "target": r.target + "\u200b", "value": float(r.value)} for r in links.itertuples()]
        right_pad = 160
    opt = {
        "title": _title(title),
        "tooltip": {"trigger": "item", "valueFormatter": "localized"},
        "series": [{
            "type": "sankey",
            "data": nodes,
            "links": edges,
            "left": 8,
            "right": right_pad,
            "top": 48,
            "bottom": 12,
            "nodeWidth": 14,
            "nodeGap": 10,
            "emphasis": {"focus": "adjacency"},
            "lineStyle": {"color": "gradient", "curveness": 0.5, "opacity": 0.35},
        }],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)
    
    
def share_over_time(categories, series, title=None, x_label="Fiscal year", height=340, key=None):
    data = {x_label: [str(c) for c in categories]}
    for name, values in series.items():
        data[name] = _vals(values)
    df = pd.DataFrame(data)
    n = len(series)
    opt = {
        "title": _title(title),
        "tooltip": {"trigger": "axis", "valueFormatter": "localized"},
        "legend": _legend(n > 1),
        "grid": {"left": 12, "right": 12, "top": 48, "bottom": 44 if n > 1 else 12, "containLabel": True},
        "dataset": {"source": df},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value", "max": 100, "axisLabel": {"formatter": "{value}%"}},
        "series": [
            {"type": "line", "smooth": True, "stack": "total", "symbol": "none", "areaStyle": {"opacity": 0.55}}
            for _ in range(n)
        ],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)
    
    
def radar(indicators, series, title=None, height=380, key=None):
    opt = {
        "title": _title(title),
        "tooltip": {"trigger": "item"},
        "legend": {**_legend(True), "data": list(series)},
        "radar": {
            "indicator": [{"name": n, "max": m} for n, m in indicators],
            "center": ["50%", "52%"],
            "radius": "60%",
        },
        "series": [{
            "type": "radar",
            "data": [{"name": k, "value": v, "areaStyle": {"opacity": 0.2}} for k, v in series.items()],
        }],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)
    
    
def bump(categories, series, title=None, x_label="Fiscal year", max_rank=20, height=440, key=None):
    data = {x_label: [str(c) for c in categories]}
    for name, values in series.items():
        data[name] = _vals(values)
    df = pd.DataFrame(data)
    opt = {
        "title": _title(title),
        "tooltip": {"trigger": "axis"},
        "legend": _legend(True),
        "grid": {"left": 12, "right": 24, "top": 48, "bottom": 44, "containLabel": True},
        "dataset": {"source": df},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value", "inverse": True, "min": 1, "max": max_rank, "interval": 1, "name": "Rank"},
        "series": [
            {"type": "line", "symbolSize": 9, "smooth": 0.25, "lineStyle": {"width": 3}, "emphasis": {"focus": "series"}}
            for _ in series
        ],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)
    
def log_bar(categories, series, title=None, x_label="Measure", y_label="Value (log scale)", height=340, key=None):
    data = {x_label: [str(c) for c in categories]}
    for name, values in series.items():
        data[name] = _vals(values)
    df = pd.DataFrame(data)
    n = len(series)
    opt = {
        "title": _title(title),
        "tooltip": {"trigger": "axis", "valueFormatter": "localized"},
        "legend": _legend(n > 1),
        "grid": {"left": 12, "right": 12, "top": 48, "bottom": 44 if n > 1 else 12, "containLabel": True},
        "dataset": {"source": df},
        "xAxis": {"type": "category", "axisLabel": {"interval": 0, "rotate": 15}},
        "yAxis": {
            "type": "log",
            "logBase": 10,
            "name": y_label,
            "nameLocation": "middle",
            "nameGap": 48,
            "axisLabel": {"formatter": "compact"},
        },
        "series": [{"type": "bar", "barMaxWidth": 26} for _ in range(n)],
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }
    _render(opt, title, height, key)