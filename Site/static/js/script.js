function see_menu (menu_button, menu, img) {
        if (menu.style.display == 'none') {
                menu.style.display = 'block';
                var button_class = menu_button.className;
                menu_button.className = button_class.replace(' ', ' pressed');
                img.setAttribute('src', '/static/img/menu_pressed.png');
        }
        else {
                menu.style.display = 'none';
                var button_class = menu_button.className;
                menu_button.className = button_class.replace('pressed', '');
                img.setAttribute('src', '/static/img/menu.png');
        }
}
function see_user (menu_button, menu) {
        if (menu.style.display == 'none') {
                menu.style.display = 'block';
                var button_class = menu_button.className;
                menu_button.className = button_class.replace(' ', ' pressed');
        }
        else {
                menu.style.display = 'none';
                var button_class = menu_button.className;
                menu_button.className = button_class.replace('pressed', '');
        }
}

// ===== Снегопад: снежинки падают от нижней кромки шапки =====
var SVG_NS = 'http://www.w3.org/2000/svg';
var SNOW_STORAGE_KEY = 'snowEnabled';
var SNOW_DENSITY = 25; // N ~ 1/D
var SNOW_MAX = 60;
var SNOW_MIN = 20;
var snowLayer = null;
var snowEnabled = true;

// Проверка matchMedia убрана: снег включён безусловно,
// отключение — только вручную кнопкой (выбор сохраняется в localStorage).
function snow_restore_pref () {
        try {
                var saved = localStorage.getItem(SNOW_STORAGE_KEY);
                snowEnabled = (saved === null) ? true : (saved === '1');
        } catch (e) {
                snowEnabled = true; // нет доступа к localStorage — снег просто включён
        }
}

/* SVG-снежинка: строится кодом, поэтому у каждой свой узор —
   6 лучей с веточками под 60 градусов и точка в центре.
   fill/stroke = currentColor, цвет задаётся из CSS (.snow-svg). */
function snow_add_line (parent, x1, y1, x2, y2) {
        var line = document.createElementNS(SVG_NS, 'line');
        line.setAttribute('x1', x1.toFixed(2));
        line.setAttribute('y1', y1.toFixed(2));
        line.setAttribute('x2', x2.toFixed(2));
        line.setAttribute('y2', y2.toFixed(2));
        parent.appendChild(line);
}

function snowflake_svg_element () {
        var svg = document.createElementNS(SVG_NS, 'svg');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('class', 'snow-svg');
        svg.setAttribute('aria-hidden', 'true');

        var g = document.createElementNS(SVG_NS, 'g');
        g.setAttribute('fill', 'none');
        g.setAttribute('stroke', 'currentColor');
        g.setAttribute('stroke-width', (1 + Math.random() * 0.8).toFixed(2));
        g.setAttribute('stroke-linecap', 'round');

        var R = 10;                                    // длина луча
        var branchStart = 4 + Math.random() * 2;       // где начинаются веточки
        var branchLen = 2.5 + Math.random() * 1.5;     // длина веточек

        for (var i = 0; i < 6; i++) {
                var a = i * Math.PI / 3;
                var ux = Math.cos(a), uy = Math.sin(a);
                snow_add_line(g, 12, 12, 12 + ux * R, 12 + uy * R);
                for (var s = -1; s <= 1; s += 2) {
                        var ba = a + s * Math.PI / 3;
                        snow_add_line(g,
                                12 + ux * branchStart, 12 + uy * branchStart,
                                12 + ux * branchStart + Math.cos(ba) * branchLen,
                                12 + uy * branchStart + Math.sin(ba) * branchLen);
                }
        }
        var dot = document.createElementNS(SVG_NS, 'circle');
        dot.setAttribute('cx', '12');
        dot.setAttribute('cy', '12');
        dot.setAttribute('r', '1.2');
        dot.setAttribute('fill', 'currentColor');
        dot.setAttribute('stroke', 'none');
        g.appendChild(dot);

        svg.appendChild(g);
        return svg;
}

function build_layer () {
        if (snowLayer) return; // уже создано
        snowLayer = document.createElement('div');
        snowLayer.className = 'snow-layer';
        document.body.appendChild(snowLayer);
        snow_start();
}

function destroy_layer () {
        if (snowLayer && snowLayer.parentNode) {
                snowLayer.parentNode.removeChild(snowLayer);
        }
        snowLayer = null;
}

function add_toggle_button () {
        if (document.getElementById('snow-toggle')) return;
        var center = document.createElement('center');
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.id = 'snow-toggle';
        btn.title = 'Включить/выключить снег';
        btn.setAttribute('aria-pressed', 'true');
        btn.style.height = '40px';
        btn.style.width = '40px';
        btn.style.border = 'none';
        btn.style.background = 'none';
        btn.appendChild(snowflake_svg_element());
        btn.addEventListener('click', toggle_snow);
        center.appendChild(btn);
        document.getElementById('menu').appendChild(center);
}

function update_toggle_button () {
        var btn = document.getElementById('snow-toggle');
        if (!btn) return;
        btn.classList.toggle('snow-off', !snowEnabled);
        btn.setAttribute('aria-pressed', snowEnabled ? 'true' : 'false');
}

function toggle_snow () {
        snowEnabled = !snowEnabled;
        try { localStorage.setItem(SNOW_STORAGE_KEY, snowEnabled ? '1' : '0'); } catch (e) {}
        if (snowEnabled) {
                build_layer();
        } else {
                destroy_layer();
        }
        update_toggle_button();
}

/* Три вложенных элемента, каждый со своей анимацией:
   .snowflake — падение по вертикали,
   .snow-sway — покачивание по горизонтали,
   .snow-svg  — вращение. */
function snow_add_flake (layer) {
        var flake = document.createElement('div');
        flake.className = 'snowflake';

        var sway = document.createElement('div');
        sway.className = 'snow-sway ' + (Math.random() < 0.5 ? 'snow-sway-a' : 'snow-sway-b');

        var size = 8 + Math.random() * 16;                 // 8..24 px
        var x = Math.random() * 100;                       // горизонталь, %
        var duration = (6 + Math.random() * 10).toFixed(2) + 's'; // падение 6..16 s
        var spin = (2 + Math.random() * 4).toFixed(2) + 's';      // оборот 2..6 s
        var swayDur = (3 + Math.random() * 4).toFixed(2) + 's';   // покачивание 3..7 s

        flake.style.left = x + '%';
        flake.style.width = size.toFixed(1) + 'px';
        flake.style.height = size.toFixed(1) + 'px';
        // полупрозрачность задаём на .snow-sway: ключевые кадры snow-fall
        // управляют opacity самого .snowflake и перезаписали бы inline-значение
        sway.style.opacity = (0.5 + Math.random() * 0.5).toFixed(2);

        // отрицательная задержка — снежинка сразу оказывается «в середине полёта»,
        // поэтому снег идёт с первой секунды загрузки страницы
        flake.style.animationDuration = duration;
        flake.style.animationDelay = '-' + (Math.random() * parseFloat(duration)).toFixed(2) + 's';
        sway.style.animationDuration = swayDur;
        sway.style.animationDelay = '-' + (Math.random() * parseFloat(swayDur)).toFixed(2) + 's';

        var svg = snowflake_svg_element();
        svg.style.animationDuration = spin;
        svg.style.animationDelay = '-' + (Math.random() * parseFloat(spin)).toFixed(2) + 's';

        sway.appendChild(svg);
        flake.appendChild(sway);
        layer.appendChild(flake);
}

function snow_start () {
        if (!snowLayer) return;
        var header = document.querySelector('.navbar');
        var top = header ? header.offsetHeight : 100;
        snowLayer.style.top = top + 'px';

        // пересоздать снежинки (например, после изменения размера окна)
        while (snowLayer.firstChild) snowLayer.removeChild(snowLayer.firstChild);

        var count = Math.min(SNOW_MAX, Math.max(SNOW_MIN, Math.floor(window.innerWidth / SNOW_DENSITY)));
        for (var i = 0; i < count; i++) {
                snow_add_flake(snowLayer);
        }
}

document.addEventListener('DOMContentLoaded', make_snow);
var snow_resize_timer = null;
window.addEventListener('resize', function () {
        clearTimeout(snow_resize_timer);
        snow_resize_timer = setTimeout(function () {
                if (snowEnabled) snow_start();
        }, 300);
});

function make_snow () {
        snow_restore_pref();
        add_toggle_button();
        update_toggle_button();
        if (snowEnabled) build_layer();
}
