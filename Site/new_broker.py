from flask import Blueprint, send_file, render_template, request, jsonify, redirect, current_app
from datetime import timedelta as td
from datetime import datetime as dt
import matplotlib
matplotlib.use('Agg')          # до импорта pyplot — иначе Flask в потоках может падать
import matplotlib.pyplot as plt
import plotly.express as px
from requests import get
import pandas as pd
import json
import math
import io
import os

app = Blueprint("new_broker", __name__)   # регистрировать БЕЗ url_prefix, иначе пути задвоятся
dayses = [3, 5, 7, 10, 15, 20, 30]

MY_TOKEN = os.environ.get("UMS_TOKEN", "s3cr3t-token")

# --- Мост к Умному Дому Яндекса ---

# Формат источника (всегда такой):
# {"Um1": {"Temperature": "1.35", "Humidity": "100.00", "Pressure": "101053.12"}, ...}

PROPERTY_MAP = {
    "Temperature": ("temperature", "unit.temperature.celsius"),
    "Humidity":    ("humidity",    "unit.percent"),
    "Pressure":    ("pressure",    "unit.pressure.pascal"),  # для мм рт. ст. — unit.pressure.mmhg
}
INSTANCE_ORDER = ["temperature", "humidity", "pressure"]

_cache: dict = {}
_cache_mtime = 0.0


def fetch_current():
    """Читает файл-срез 'data'. Перечитывается только при изменении файла (по mtime).
    Значения 'nan' пропускаются, иначе в панель уйдёт мусор."""
    global _cache, _cache_mtime
    mtime = os.path.getmtime('data')
    if mtime != _cache_mtime:
        raw: dict = json.loads(open('data', 'r').read())
        devices = {}
        for dev, metrics in raw.items():
            props = {}
            for key, v in metrics.items():
                if key in PROPERTY_MAP:
                    val = float(v)
                    if not math.isnan(val):
                        props[key] = val
            if props:
                devices[dev] = props
        _cache_mtime = mtime
        _cache = devices
    return _cache


def build_devices():
    return [{
        "id": dev.lower(),
        "name": f"Метеостанция {dev}",
        "description": "Метеоданные",
        "type": "devices.types.sensor",
        "capabilities": [],
        "properties": [
            {"type": "devices.properties.float", "retrievable": True,
             "parameters": {"instance": PROPERTY_MAP[key][0],
                            "unit": PROPERTY_MAP[key][1]}}
            for key in PROPERTY_MAP if key in metrics
        ],
    } for dev, metrics in fetch_current().items()]


def build_state(dev_id: str):
    for dev, metrics in fetch_current().items():
        if dev.lower() == dev_id:
            return [
                {"type": "devices.properties.float",
                 "state": {"instance": PROPERTY_MAP[key][0],
                           "value": round(metrics[key], 1)}}
                for key in PROPERTY_MAP if key in metrics
            ]
    return []


def auth_ok():
    return True


# --- Привязка аккаунта ---

@app.route("/Ums/authorize", methods=["GET", "POST"])
def authorize():
    if request.method == "POST":
        state = request.form.get("state", "")
        redirect_uri = request.form.get("redirect_uri", "")
    else:
        state = request.args.get("state", "")
        redirect_uri = request.args.get("redirect_uri", "")
    if redirect_uri:
        sep = "&" if "?" in redirect_uri else "?"
        return redirect(f"{redirect_uri}{sep}state={state}&code=test_code")
    return "<h3>Привязка метеостанции выполнена</h3>", 200


@app.route("/Ums/token", methods=["POST"])
def token():
    return jsonify({"access_token": MY_TOKEN, "token_type": "bearer",
                    "expires_in": 315360000, "refresh_token": "not-needed"})


# --- Эндпоинты УДЯ ---

@app.route("/Ums/v1.0", methods=["GET", "HEAD"])
def udya_index():
    return "OK"


@app.route("/Ums/v1.0/user/unlink", methods=["POST"])
def udya_unlink():
    return jsonify({})


@app.route("/Ums/v1.0/user/devices", methods=["GET", "POST"])
def udya_devices():
    if not auth_ok():
        return jsonify({"error": "unauthorized"}), 401
    return jsonify({"request_id": "devices-list",
                    "payload": {"user_id": "local",
                                "devices": build_devices()}})


@app.route("/Ums/v1.0/user/devices/query", methods=["POST"])
def udya_query():
    if not auth_ok():
        return jsonify({"error": "unauthorized"}), 401
    wanted = request.get_json(silent=True) or {}
    ids = {d["id"] for d in (wanted.get("payload") or {}).get("devices", [])}
    return jsonify({"request_id": "devices-query",
                    "payload": {"devices": [
                        {"id": did, "properties": build_state(did)}
                        for did in ids if build_state(did)]}})


@app.route("/Ums/v1.0/user/devices/action", methods=["POST"])
def udya_action():
    if not auth_ok():
        return jsonify({"error": "unauthorized"}), 401
    return jsonify({"request_id": "devices-action", "payload": {"devices": []}})


# --- Графики и прочие маршруты ---

@app.route('/Ums/text')
def sr():
    data: dict[str, dict[str, str]] = json.loads(open('data', 'r').read())
    return jsonify(data)


@app.route('/Ums/secret')
def show_graph():
    today = dt.today().strftime('%Y.%m.%d')
    if os.path.isfile(f'graph/{today}'):
        datae: dict[str, dict[str, str]] = json.loads(
            open(f'graph/{today}', 'r').read())
        plt.figure()
        plt.plot([dt.strptime(t, '%Y.%m.%d %H:%M:%S') for t in datae],
                 [[float(datae[t][k]) for k in datae[t]] for t in datae])
        plt.title("График УМа")
        plt.xlabel("Время")
        plt.ylabel("Значение")
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        plt.close()                       # иначе фигуры копятся в памяти
        buf.seek(0)
        return send_file(buf, mimetype='image/png')
    return 'Запустите "Брокер" для работы данной вкладки.'


@app.route('/Ums')
def index():
    date = request.args.get('date')
    if not date:
        date = dt.today().strftime("%Y.%m.%d")
    dt_0 = (dt.strptime(date, '%Y.%m.%d') - td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') >= dt(2025, 8, 18) else None
    dt_1 = (dt.strptime(date, '%Y.%m.%d') + td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') < dt.today() - td(1) else None
    if date in os.listdir('graph'):
        datae: dict[str, dict[str, str]] = json.loads(
            open(f'graph/{date}', 'r').read())
        weather: dict[str, list] = dict(topic=[], time=[], value=[])
        for time in datae:
            for data in datae[time]:
                if 'P' not in data:
                    weather['topic'].append(data)
                    weather['time'].append(
                        dt.strptime(time, '%Y.%m.%d %H:%M:%S'))
                    weather['value'].append(float(datae[time][data]))
        df = pd.DataFrame(weather)
        df['value'] = df.groupby('topic')['value'].transform(
            lambda x: x.rolling(window=10, min_periods=1).mean())
        fig = px.line(df, 'time', 'value', color="topic", markers=True)
        graph_html = fig.to_html(full_html=False)
        return render_template('graph.html', graph=graph_html, dayses=dayses,
                               name=current_app.config['name'],
                               dt_0=dt_0, dt_1=dt_1)
    else:
        return f'''
Неправильный формат даты.
<br>
<a style="color: chocolate; text-decoration: none;" href="{("/Ums?date=" + dt_0) if dt_0 else ""}" title="{dt_0 if dt_0 else "Дальше данных нет!"}">-1 день</a>
<a style="color: chocolate; text-decoration: none;" href="{("/Ums?date=" + dt_1) if dt_1 else ""}" title="{dt_1 if dt_1 else "Дальше данных нет!"}">+1 день</a>
'''


@app.route('/Ums/hard')
def hindex():
    date = request.args.get('date')
    if not date:
        date = dt.today().strftime("%Y.%m.%d")
    dt_0 = (dt.strptime(date, '%Y.%m.%d') - td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') >= dt(2025, 8, 18) else None
    dt_1 = (dt.strptime(date, '%Y.%m.%d') + td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') < dt.today() - td(1) else None
    if date in os.listdir('graph'):
        datae: dict[str, dict[str, str]] = json.loads(
            open(f'graph/{date}', 'r').read())
        weather: dict[str, list] = dict(topic=[], time=[], value=[])
        for time in datae:
            for data in datae[time]:
                if 'P' not in data:
                    weather['topic'].append(data)
                    weather['time'].append(
                        dt.strptime(time, '%Y.%m.%d %H:%M:%S'))
                    weather['value'].append(float(datae[time][data]))
        df = pd.DataFrame(weather)
        fig = px.line(df, 'time', 'value', color="topic", markers=True)
        graph_html = fig.to_html(full_html=False)
        return render_template('graph.html', graph=graph_html, dayses=dayses,
                               name=current_app.config['name'],
                               dt_0=dt_0, dt_1=dt_1)
    else:
        return f'''
Неправильный формат даты.
<br>
<a style="color: chocolate; text-decoration: none;" href="{("/Ums?date=" + dt_0) if dt_0 else ""}" title="{dt_0 if dt_0 else "Дальше данных нет!"}">-1 день</a>
<a style="color: chocolate; text-decoration: none;" href="{("/Ums?date=" + dt_1) if dt_1 else ""}" title="{dt_1 if dt_1 else "Дальше данных нет!"}">+1 день</a>
'''


@app.route('/Ums/pressure')
def press():
    date = request.args.get('date')
    if not date:
        date = dt.today().strftime("%Y.%m.%d")
    dt_0 = (dt.strptime(date, '%Y.%m.%d') - td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') > dt(2026, 1, 1) else None
    dt_1 = (dt.strptime(date, '%Y.%m.%d') + td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') < dt.today() - td(1) else None
    if date in os.listdir('graph'):
        datae: dict[str, dict[str, str]] = json.loads(
            open(f'graph/{date}', 'r').read())
        weather: dict[str, list] = dict(topic=[], time=[], value=[])
        for time in datae:
            for data in datae[time]:
                if 'P' in data:
                    weather['topic'].append(data)
                    weather['time'].append(
                        dt.strptime(time, '%Y.%m.%d %H:%M:%S'))
                    weather['value'].append(
                        float(datae[time][data]) / (400 / 3))
        df = pd.DataFrame(weather)
        df['value'] = df.groupby('topic')['value'].transform(
            lambda x: x.rolling(window=10, min_periods=1).mean())
        fig = px.line(df, 'time', 'value', color="topic", markers=True)
        graph_html = fig.to_html(full_html=False)
        return render_template('graph.html', graph=graph_html, dayses=dayses,
                               name=current_app.config['name'],
                               dt_0=dt_0, dt_1=dt_1)
    else:
        return f'''
Неправильный формат даты.
<br>
<a style="color: chocolate; text-decoration: none;" href="{("/Ums?date=" + dt_0) if dt_0 else ""}" title="{dt_0 if dt_0 else "Дальше данных нет!"}">-1 день</a>
<a style="color: chocolate; text-decoration: none;" href="{("/Ums?date=" + dt_1) if dt_1 else ""}" title="{dt_1 if dt_1 else "Дальше данных нет!"}">+1 день</a>
'''


@app.route('/Ums/pressure/hard')
def hpress():
    date = request.args.get('date')
    if not date:
        date = dt.today().strftime("%Y.%m.%d")
    dt_0 = (dt.strptime(date, '%Y.%m.%d') - td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') > dt(2026, 1, 1) else None
    dt_1 = (dt.strptime(date, '%Y.%m.%d') + td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') < dt.today() - td(1) else None
    if date in os.listdir('graph'):
        datae: dict[str, dict[str, str]] = json.loads(
            open(f'graph/{date}', 'r').read())
        weather: dict[str, list] = dict(topic=[], time=[], value=[])
        for time in datae:
            for data in datae[time]:
                if 'P' in data:
                    weather['topic'].append(data)
                    weather['time'].append(
                        dt.strptime(time, '%Y.%m.%d %H:%M:%S'))
                    weather['value'].append(
                        float(datae[time][data]) / (400 / 3))
        df = pd.DataFrame(weather)
        fig = px.line(df, 'time', 'value', color="topic", markers=True)
        graph_html = fig.to_html(full_html=False)
        return render_template('graph.html', graph=graph_html, dayses=dayses,
                               name=current_app.config['name'],
                               dt_0=dt_0, dt_1=dt_1)
    else:
        return f'''
Неправильный формат даты.
<br>
<a style="color: chocolate; text-decoration: none;" href="{("/Ums?date=" + dt_0) if dt_0 else ""}" title="{dt_0 if dt_0 else "Дальше данных нет!"}">-1 день</a>
<a style="color: chocolate; text-decoration: none;" href="{("/Ums?date=" + dt_1) if dt_1 else ""}" title="{dt_1 if dt_1 else "Дальше данных нет!"}">+1 день</a>
'''


@app.route('/Ums/for/<days>')
def exindex(days):
    days = int(days)
    if days not in dayses:
        return '<script>alert("Хитро")</script><meta http-equiv="refresh" content="0; URL=/Ums" />'
    weather: dict[str, list] = dict(topic=[], time=[], value=[])
    for date in [f for f in os.listdir('graph') if len(f) == 10][-days:]:
        if len(date) == 10:
            datae: dict[str, dict[str, str]] = json.loads(
                open(f'graph/{date}', 'r').read())
            for time in datae:
                for data in datae[time]:
                    if 'P' not in data:
                        weather['topic'].append(data)
                        weather['time'].append(
                            dt.strptime(time, '%Y.%m.%d %H:%M:%S'))
                        weather['value'].append(float(datae[time][data]))
    df = pd.DataFrame(weather)
    df['value'] = df.groupby('topic')['value'].transform(
        lambda x: x.rolling(window=10, min_periods=1).mean())
    fig = px.line(df, 'time', 'value', color="topic", markers=True)
    graph_html = fig.to_html(full_html=False)
    return render_template('graph.html', graph=graph_html, dayses=dayses,
                           name=current_app.config['name'])


@app.route('/Ums/hard/for/<days>')
def exhindex(days: int):
    days = int(days)
    if days not in dayses:
        return '<script>alert("Хитро")</script><meta http-equiv="refresh" content="0; URL=/Ums" />'
    weather: dict[str, list] = dict(topic=[], time=[], value=[])
    for date in [f for f in os.listdir('graph') if len(f) == 10][-days:]:
        if len(date) == 10:
            datae: dict[str, dict[str, str]] = json.loads(
                open(f'graph/{date}', 'r').read())
            for time in datae:
                for data in datae[time]:
                    if 'P' not in data:
                        weather['topic'].append(data)
                        weather['time'].append(
                            dt.strptime(time, '%Y.%m.%d %H:%M:%S'))
                        weather['value'].append(float(datae[time][data]))
    df = pd.DataFrame(weather)
    fig = px.line(df, 'time', 'value', color="topic", markers=True)
    graph_html = fig.to_html(full_html=False)
    return render_template('graph.html', graph=graph_html, dayses=dayses,
                           name=current_app.config['name'])



@app.route('/Ums/pressure/for/<days>')
def express(days: int):
    days = int(days)
    if days not in dayses:
        return '<script>alert("Хитро")</script><meta http-equiv="refresh" content="0; URL=/Ums" />'
    weather: dict[str, list] = dict(topic=[], time=[], value=[])
    for date in [f for f in os.listdir('graph') if len(f) == 10][-days:]:
        datae: dict[str, dict[str, str]] = json.loads(
            open(f'graph/{date}', 'r').read())
        for time in datae:
            for data in datae[time]:
                if 'P' in data:
                    weather['topic'].append(data)
                    weather['time'].append(
                        dt.strptime(time, '%Y.%m.%d %H:%M:%S'))
                    weather['value'].append(
                        float(datae[time][data]) / (400 / 3))
    df = pd.DataFrame(weather)
    df['value'] = df.groupby('topic')['value'].transform(
        lambda x: x.rolling(window=10, min_periods=1).mean())
    fig = px.line(df, 'time', 'value', color="topic", markers=True)
    graph_html = fig.to_html(full_html=False)
    return render_template('graph.html', graph=graph_html, dayses=dayses,
                            name=current_app.config['name'])


@app.route('/Ums/pressure/hard/for/<days>')
def exhpress(days: int):
    days = int(days)
    if days not in dayses:
        return '<script>alert("Хитро")</script><meta http-equiv="refresh" content="0; URL=/Ums" />'
    weather: dict[str, list] = dict(topic=[], time=[], value=[])
    for date in [f for f in os.listdir('graph') if len(f) == 10][-days:]:
        datae: dict[str, dict[str, str]] = json.loads(
            open(f'graph/{date}', 'r').read())
        for time in datae:
            for data in datae[time]:
                if 'P' in data:
                    weather['topic'].append(data)
                    weather['time'].append(
                        dt.strptime(time, '%Y.%m.%d %H:%M:%S'))
                    weather['value'].append(
                        float(datae[time][data]) / (400 / 3))
    df = pd.DataFrame(weather)
    fig = px.line(df, 'time', 'value', color="topic", markers=True)
    graph_html = fig.to_html(full_html=False)
    return render_template('graph.html', graph=graph_html, dayses=dayses,
                            name=current_app.config['name'])


@app.route('/sun')
def sun():
    date = request.args.get('date')
    if not date:
        date = dt.today().strftime("%Y.%m.%d")
    dt_0 = (dt.strptime(date, '%Y.%m.%d') - td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') >= dt(2025, 8, 18) else None
    dt_1 = (dt.strptime(date, '%Y.%m.%d') + td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') < dt.today() - td(1) else None
    clean_date = date.replace('.', '')
    open(f'sun/{date}', 'w').write(
        get(f'https://xras.ru/txt/xray_S0KJ_{clean_date}.json').text)
    datae: list[dict[str, str]] = json.loads(
        open(f'sun/{date}', 'r').read())['data']
    weather: dict[str, list] = dict(time=[], value=[])
    for tv in datae:
        weather['time'].append(dt.strptime(tv['time'], '%Y-%m-%dT%H:%M:%S'))
        weather['value'].append(math.log(float(tv['long']), 10) * 0.000001)
    df = pd.DataFrame(weather)
    fig = px.line(df, 'time', 'value', markers=True)
    fig.update_layout(
        legend=dict(x=.5, xanchor="center"),
        title='Вспышки на Солнце (GOES-18)',
        xaxis_title="Время (UTC+3)",
        yaxis_title="Вт/м²")
    fig.update_yaxes(range=[-9 * 0.000001, -2 * 0.000001],
                     tickvals=[-9 * 0.000001, -8 * 0.000001, -7 * 0.000001, -6 *
                               0.000001, -5 * 0.000001, -4 * 0.000001, -3 * 0.000001, -2 * 0.000001],
                     ticktext=['10⁻⁹', '10⁻⁸(A)', '10⁻⁷(B)', '10⁻⁶(C)', '10⁻⁵(M)', '10⁻⁴(X)', '10⁻³(X10)', '10⁻²'])
    fig.update_xaxes(range=[dt.strptime(date, '%Y.%m.%d') - td(1),
                            dt.strptime(date + ' 23:59', '%Y.%m.%d %H:%M')])
    graph_html = fig.to_html(full_html=False)
    return render_template('sun.html', graph=graph_html,
                           name=current_app.config['name'],
                           dt_0=dt_0, dt_1=dt_1, loc=locate())


@app.route('/sun/average')
def sunaver():
    date = request.args.get('date')
    if not date:
        date = dt.today().strftime("%Y.%m.%d")
    dt_0 = (dt.strptime(date, '%Y.%m.%d') - td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') >= dt(2025, 8, 18) else None
    dt_1 = (dt.strptime(date, '%Y.%m.%d') + td(1)).strftime(
        '%Y.%m.%d') if dt.strptime(date, '%Y.%m.%d') < dt.today() - td(1) else None
    clean_date = date.replace('.', '')
    open(f'sun/{date}', 'w').write(
        get(f'https://xras.ru/txt/xray_S0KJ_{clean_date}.json').text)
    datae: list[dict[str, str]] = json.loads(
        open(f'sun/{date}', 'r').read())['data']
    weather: dict[str, list] = dict(time=[], value=[], type=[])
    sun_values: list[float] = []
    for tv in datae:
        value = math.log(float(tv['long']), 10) * 0.000001
        sun_values.append(value)
        weather['time'].append(dt.strptime(tv['time'], '%Y-%m-%dT%H:%M:%S'))
        weather['value'].append(value)
        weather['type'].append('SA')
        weather['time'].append(dt.strptime(tv['time'], '%Y-%m-%dT%H:%M:%S'))
        weather['value'].append(sum(sun_values) / len(sun_values))
        weather['type'].append('Среднее')
    df = pd.DataFrame(weather)
    fig = px.line(df, 'time', 'value', color='type', markers=True)
    fig.update_layout(
        legend=dict(x=.5, xanchor="center"),
        title='Вспышки на Солнце (GOES-18)',
        xaxis_title="Время (UTC+3)",
        yaxis_title="Вт/м²")
    fig.update_yaxes(range=[-9 * 0.000001, -2 * 0.000001],
                     tickvals=[-9 * 0.000001, -8 * 0.000001, -7 * 0.000001, -6 *
                               0.000001, -5 * 0.000001, -4 * 0.000001, -3 * 0.000001, -2 * 0.000001],
                     ticktext=['10⁻⁹', '10⁻⁸(A)', '10⁻⁷(B)', '10⁻⁶(C)', '10⁻⁵(M)', '10⁻⁴(X)', '10⁻³(X10)', '10⁻²'])
    fig.update_xaxes(range=[dt.strptime(date, '%Y.%m.%d') - td(1),
                            dt.strptime(date + ' 23:59', '%Y.%m.%d %H:%M')])
    graph_html = fig.to_html(full_html=False)
    return render_template('sun.html', graph=graph_html, dt_0=dt_0, dt_1=dt_1,
                           name=current_app.config['name'])


def locate():
    URL = 'https://api.sunrise-sunset.org/json'
    par = {'lat': 60, 'lng': 30}
    res = get(URL, params=par, timeout=60)
    res: dict[str, str] = res.json()['results']

    ch = int(dt.now().strftime("%H"))
    cm = int(dt.now().strftime("%M"))

    uh = int(res['sunrise'][:res['sunrise'].find(':')]) + 3
    um = int(res['sunrise'][res['sunrise'].find(':') + 1:res['sunrise'].rfind(':')])
    dh = int(res['sunset'][:res['sunset'].find(':')]) + 12 + 3
    dm = int(res['sunset'][res['sunset'].find(':') + 1:res['sunset'].rfind(':')])

    a1 = ch - uh
    a2 = cm - um
    a4 = a1 * 60 + a2
    a7 = (dh - uh) * 60 + (dm - um)
    q = a4 / (a7 / 180)

    q1 = (q * 5) / 9
    qw = str(int(q1)) + "%"
    ni = "мин."
    nii = "ч."
    if q > 180:
        q1 = ((ch * 60 + cm) - (dh * 60 + dm)) % 60
        q2 = int(((ch * 60 + cm) - (dh * 60 + dm)) / 60)
        if int(str(q1)[-1]) == 1:
            ni = "минуту"
        if int(str(q1)[-1]) > 4:
            ni = "минут"
        elif 1 < int(str(q1)[-1]) < 5:
            ni = "минуты"
        if int(str(q2)[-1]) == 1:
            nii = "час"
        if int(str(q2)[-1]) > 2:
            nii = "часа"
        elif int(str(q2)[-1]) in [0, 5, 6, 7, 8, 9]:
            nii = "часов"
        return f"Солнце зашло за горизонт {q2} {nii} {q1} {ni} назад."
    if q < 0:
        q1 = ((uh * 60 + um) - (ch * 60 + cm)) % 60
        q2 = int(((uh * 60 + um) - (ch * 60 + cm)) / 60)
        if int(str(q1)[-1]) == 1:
            ni = "минуту"
        if int(str(q1)[-1]) > 4:
            ni = "минут"
        elif 1 < int(str(q1)[-1]) < 5:
            ni = "минуты"
        if int(str(q2)[-1]) == 1:
            nii = "час"
        if int(str(q2)[-1]) > 2:
            nii = "часа"
        elif int(str(q2)[-1]) in [0, 5, 6, 7, 8, 9]:
            nii = "часов"
        return f"Солнце взайдёт из-за горизонта через {q2} {nii} {q1} {ni}."
    return f'Солнце прошло {qw} своего дневного пути по небосводу.'
