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
function make_snow () {
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
                return; // пользователь отключил анимации — снега не будет
        }
        var header = document.querySelector('.navbar');
        var layer = document.createElement('div');
        layer.className = 'snow-layer';
        // слой начинается сразу под шапкой
        if (header) {
                layer.style.top = header.offsetHeight + 'px';
        }
        document.body.appendChild(layer);

        var chars = ['\u2744', '\u2745', '\u2746', '\u2022']; // ❄ ❅ ❆ •
        var count = Math.min(60, Math.max(20, Math.floor(window.innerWidth / 25)));
        for (var i = 0; i < count; i++) {
                var flake = document.createElement('span');
                flake.className = 'snowflake';
                flake.textContent = chars[Math.floor(Math.random() * chars.length)];
                flake.style.left = (Math.random() * 100) + '%';
                flake.style.fontSize = (0.4 + Math.random() * 0.9) + 'rem';
                flake.style.opacity = (0.4 + Math.random() * 0.6).toFixed(2);
                flake.style.setProperty('--drift', ((Math.random() * 120) - 60) + 'px');
                var duration = (6 + Math.random() * 10).toFixed(2);      // 6..16s
                flake.style.animationDuration = duration + 's';
                flake.style.animationDelay = '-' + (Math.random() * duration) + 's'; // сразу в движении
                layer.appendChild(flake);
        }
}

document.addEventListener('DOMContentLoaded', make_snow);
