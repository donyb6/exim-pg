import streamlit as st


def _vals(v):
    return v.tolist() if hasattr(v, "tolist") else list(v)


def _base(title, legend):
    return {
        "title": {"text": title or "", "textStyle": {"fontSize": 14}},
        "tooltip": {"trigger": "axis"},
        "legend": {
            "show": legend,
            "bottom": 0,
            "icon": "circle",
            "itemWidth": 8,
            "itemHeight": 8,
            "itemGap": 18,
        },
        "grid": {"left": 12, "right": 12, "top": 48, "bottom": 44 if legend else 12, "containLabel": True},
        "animationDuration": 900,
        "animationEasing": "cubicOut",
    }


def _axes(opt, categories):
    opt["xAxis"] = {"type": "category", "data": _vals(categories)}
    opt["yAxis"] = {"type": "value"}


def line(categories, series, title=None, height=340, key=None):
    opt = _base(title, len(series) > 1)
    _axes(opt, categories)
    opt["series"] = [{"name": n, "type": "line", "smooth": True, "data": _vals(v)} for n, v in series.items()]
    st.echarts_chart(opt, height=height, key=key, alt=title)


def bar(categories, series, title=None, height=340, key=None):
    opt = _base(title, len(series) > 1)
    _axes(opt, categories)
    opt["series"] = [{"name": n, "type": "bar", "data": _vals(v)} for n, v in series.items()]
    st.echarts_chart(opt, height=height, key=key, alt=title)


def donut(labels, values, title=None, center=None, sub=None, height=340, key=None):
    opt = _base(title, True)
    del opt["grid"]
    opt["tooltip"] = {"trigger": "item", "formatter": "{b}: {c} ({d}%)"}
    if center:
        opt["title"] = [
            opt["title"],
            {
                "text": center,
                "subtext": sub or "",
                "left": "center",
                "top": int(height * 0.44) - 26,
                "textStyle": {"fontSize": 22, "fontWeight": "bold"},
                "subtextStyle": {"fontSize": 12},
            },
        ]
    opt["series"] = [{
        "type": "pie",
        "radius": ["52%", "72%"],
        "center": ["50%", "44%"],
        "padAngle": 3,
        "itemStyle": {"borderRadius": 10},
        "label": {"show": False},
        "emphasis": {"label": {"show": False}},
        "data": [{"name": str(n), "value": float(v)} for n, v in zip(labels, values)],
    }]
    st.echarts_chart(opt, height=height, key=key, alt=title)