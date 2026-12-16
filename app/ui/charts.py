from streamlit_echarts import st_echarts

from ui.theme import get_palette


def _vals(v):
    return v.tolist() if hasattr(v, "tolist") else list(v)


def _base(title=None, start=0):
    p = get_palette()
    return {
        "color": p["colors"][start:] + p["colors"][:start],
        "backgroundColor": "transparent",
        "textStyle": {"color": p["text"]},
        "title": {"text": title or "", "textStyle": {"color": p["text"], "fontSize": 14}},
        "tooltip": {"trigger": "axis"},
        "grid": {"left": 12, "right": 12, "top": 48, "bottom": 12, "containLabel": True},
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }


def _axes(opt, categories):
    p = get_palette()
    opt["xAxis"] = {"type": "category", "data": _vals(categories), "axisLabel": {"color": p["text"]}}
    opt["yAxis"] = {"type": "value", "axisLabel": {"color": p["text"]}, "splitLine": {"lineStyle": {"color": p["grid"]}}}


def _legend(opt, series):
    p = get_palette()
    opt["legend"] = {"top": 0, "right": 0, "textStyle": {"color": p["text"]}} if len(series) > 1 else {"show": False}


def line(categories, series, title=None, start=0, height=340, key=None):
    opt = _base(title, start)
    _legend(opt, series)
    _axes(opt, categories)
    opt["series"] = [{"name": n, "type": "line", "smooth": True, "data": _vals(v)} for n, v in series.items()]
    st_echarts(opt, height=f"{height}px", key=key)


def bar(categories, series, title=None, start=0, height=340, key=None):
    opt = _base(title, start)
    _legend(opt, series)
    _axes(opt, categories)
    opt["series"] = [{"name": n, "type": "bar", "data": _vals(v)} for n, v in series.items()]
    st_echarts(opt, height=f"{height}px", key=key)


def donut(labels, values, title=None, center=None, sub=None, height=340, key=None):
    p = get_palette()
    opt = _base(title)
    opt["tooltip"] = {"trigger": "item", "formatter": "{b}: {c} ({d}%)"}
    opt["legend"] = {"bottom": 0, "textStyle": {"color": p["text"]}}
    if center:
        opt["title"] = [
            opt["title"],
            {
                "text": center,
                "subtext": sub or "",
                "left": "center",
                "top": int(height * 0.46) - 26,
                "textStyle": {"color": p["text"], "fontSize": 22, "fontWeight": "bold"},
                "subtextStyle": {"color": p["text"], "fontSize": 12},
            },
        ]
    opt["series"] = [{
        "type": "pie",
        "radius": ["52%", "72%"],
        "center": ["50%", "46%"],
        "padAngle": 3,
        "itemStyle": {"borderRadius": 10, "borderWidth": 4, "borderColor": p["bg"]},
        "label": {"show": False},
        "emphasis": {"label": {"show": False}},
        "data": [{"name": str(n), "value": float(v)} for n, v in zip(labels, values)],
    }]
    st_echarts(opt, height=f"{height}px", key=key)