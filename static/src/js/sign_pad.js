/* Part of Odoo Community Extension. See LICENSE file for full copyright and licensing details. */
(function () {
    'use strict';

    var canvas = document.getElementById('sign-canvas');
    if (!canvas || !canvas.getContext) {
        return;
    }
    var pad = document.getElementById('sign-pad');
    var input = document.getElementById('signature-input');
    var form = document.getElementById('sign-form');
    var clearBtn = document.getElementById('sign-clear');
    var ctx = canvas.getContext('2d');
    var drawn = false;
    var drawing = false;
    var last = null;

    function setupCanvas() {
        var ratio = window.devicePixelRatio || 1;
        var rect = canvas.getBoundingClientRect();
        if (!rect.width) {
            return;
        }
        canvas.width = Math.round(rect.width * ratio);
        canvas.height = Math.round(rect.height * ratio);
        ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
        ctx.lineWidth = 2.4;
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.strokeStyle = '#12232c';
        drawn = false;
        if (pad) {
            pad.classList.remove('drawn');
        }
    }

    function point(event) {
        var rect = canvas.getBoundingClientRect();
        return {x: event.clientX - rect.left, y: event.clientY - rect.top};
    }

    function start(event) {
        event.preventDefault();
        drawing = true;
        last = point(event);
        if (canvas.setPointerCapture && event.pointerId !== undefined) {
            canvas.setPointerCapture(event.pointerId);
        }
    }

    function move(event) {
        if (!drawing) {
            return;
        }
        event.preventDefault();
        var current = point(event);
        ctx.beginPath();
        ctx.moveTo(last.x, last.y);
        ctx.lineTo(current.x, current.y);
        ctx.stroke();
        last = current;
        if (!drawn) {
            drawn = true;
            if (pad) {
                pad.classList.add('drawn');
            }
        }
    }

    function end(event) {
        if (!drawing) {
            return;
        }
        drawing = false;
        last = null;
        if (event && event.preventDefault) {
            event.preventDefault();
        }
    }

    canvas.addEventListener('pointerdown', start);
    canvas.addEventListener('pointermove', move);
    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointerleave', end);
    canvas.addEventListener('pointercancel', end);

    if (clearBtn) {
        clearBtn.addEventListener('click', function () {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            setupCanvas();
        });
    }

    if (form) {
        form.addEventListener('submit', function (event) {
            if (!drawn) {
                event.preventDefault();
                var emptyMsg = document.getElementById('sign-empty-msg');
                window.alert(emptyMsg ? emptyMsg.textContent.trim()
                    : 'Please sign in the signature area first.');
                return;
            }
            input.value = canvas.toDataURL('image/png');
        });
    }

    window.addEventListener('resize', function () {
        if (!drawn) {
            setupCanvas();
        }
    });

    setupCanvas();
})();