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
var snowLayer = null;

function make_snow () {
        if (snowLayer) return; // уже создано
        snowLayer = document.createElement('div');
        snowLayer.className = 'snow-layer';
        document.body.appendChild(snowLayer);
        snow_start();
}

// Одна снежинка: контейнер .snowflake падает сверху вниз (анимация snow-fall),
// вложенный span крутится вокруг своей оси (анимация snow-spin).
function snow_add_flake (layer, h) {
        var flake = document.createElement('div');
        flake.className = 'snowflake snow-fall';
        var inner = document.createElement('span');
        var chars = ['\u2744', '\u2745', '\u2746', '\u2022']; // ❄ ❅ ❆ •
        inner.textContent = chars[Math.floor(Math.random() * chars.length)];

        var size = 8 + Math.random() * 16;                 // 8..24 px
        var x = Math.random() * 100;                       // горизонталь, %
        var drift = (Math.random() * 120) - 60;            // боковой снос, px
        var duration = (6 + Math.random() * 10).toFixed(2) + 's'; // 6..16 s
        var spin = (2 + Math.random() * 4).toFixed(2) + 's';      // оборот за 2..6 s

        flake.style.left = x + '%';
        flake.style.width = size.toFixed(1) + 'px';
        flake.style.height = size.toFixed(1) + 'px';
        flake.style.opacity = (0.5 + Math.random() * 0.5).toFixed(2);
        flake.style.setProperty('--drift', drift.toFixed(0) + 'px');
        flake.style.setProperty('--fall', (h + 40) + 'px'); // падаем на всю высоту слоя
        flake.style.animationDuration = duration;
        // отрицательная задержка — снежинка сразу оказывается «в середине полёта»,
        // поэтому снег идёт с первой секунды загрузки страницы
        flake.style.animationDelay = '-' + (Math.random() * parseFloat(duration)).toFixed(2) + 's';

        inner.style.fontSize = size.toFixed(1) + 'px';
        inner.style.animationDuration = spin;
        inner.style.animationDelay = flake.style.animationDelay;

        flake.appendChild(inner); // без этого снежинка остаётся пустой и невидимой
        layer.appendChild(flake);
}

function snow_start () {
        if (!snowLayer) return;
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
                return; // пользователь отключил анимации — снега не будет
        }
        var header = document.querySelector('.navbar');
        var top = header ? header.offsetHeight : 100;
        snowLayer.style.top = top + 'px';
        var h = snowLayer.clientHeight || (window.innerHeight - top);

        // пересоздать снежинки (например, после изменения размера окна)
        while (snowLayer.firstChild) snowLayer.removeChild(snowLayer.firstChild);

        var count = Math.min(60, Math.max(20, Math.floor(window.innerWidth / 25)));
        for (var i = 0; i < count; i++) {
                snow_add_flake(snowLayer, h);
        }
}

document.addEventListener('DOMContentLoaded', make_snow);
var snow_resize_timer = null;
window.addEventListener('resize', function () {
        clearTimeout(snow_resize_timer);
        snow_resize_timer = setTimeout(snow_start, 300);
});
