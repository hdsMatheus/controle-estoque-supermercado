// Execute: node --test tests/camera.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const source = fs.readFileSync('app/static/js/camera.js', 'utf8');
const flush = async () => { for (let i = 0; i < 25; i++) await Promise.resolve(); };
function setup({ secure = true, delayed = false, action = 'enviar', library = true } = {}) {
    const handlers = new Map();
    const classes = new Set();
    const status = { dataset: {} };
    const photo = { value: '', files: [], addEventListener: (name, fn) => photo[name] = fn };
    const quantity = { focus() { this.focused = true; }, select() { this.selected = true; } };
    let submissions = 0, stops = 0, starts = 0, scans = 0, release, callback, button;
    const field = { dataset: { camera: action }, value: '', events: [],
        form: { requestSubmit() { submissions++; } }, dispatchEvent(e) { this.events.push(e.type); },
        focus() { this.focused = true; }, closest() { return this.parentElement; },
        parentElement: { insertBefore(b) { button = b; } } };
    const modal = { dataset: { biblioteca: '/reader.js' },
        classList: { add: (v) => classes.add(v), remove: (v) => classes.delete(v) },
        querySelector: (q) => q === '.camera-status' ? status : photo,
        addEventListener: (event, fn) => handlers.set(event, fn) };
    const emit = (event) => handlers.get(event)?.();
    const ui = { show: () => emit('shown.bs.modal'), hide() { emit('hide.bs.modal'); } };
    class Reader {
        constructor() { this.isScanning = false; }
        async start(camera, config, onRead) {
            assert.ok(classes.has('ao-vivo'), 'video must be visible before start');
            const box = config.qrbox(320, 240);
            assert.ok(box.width > 0 && box.height >= 50);
            starts++; callback = onRead;
            if (delayed) await new Promise((r) => release = r);
            this.isScanning = true;
        }
        async stop() { stops++; this.isScanning = false; }
        async scanFile() { assert.equal(this.isScanning, false); scans++; return '7891000100103'; }
    }
    const lib = { Html5Qrcode: Reader, Html5QrcodeSupportedFormats: {} };
    const scripts = [];
    const win = { isSecureContext: secure, lerFotoCodigo: (reader, file) => reader.scanFile(file, false) };
    if (library) win.__Html5QrcodeLibrary__ = lib;
    vm.runInNewContext(source, { window: win, navigator: { mediaDevices: { getUserMedia() {} } },
        Event: class { constructor(type) { this.type = type; } }, bootstrap: { Modal: { getOrCreateInstance: () => ui } },
        document: { querySelectorAll: () => [field], getElementById: (id) => id === 'janela-camera' ? modal : quantity,
            createElement: () => ({ setAttribute() {}, remove() {}, addEventListener(name, fn) { this[name] = fn; } }),
            head: { appendChild(s) { scripts.push(s); } } } });
    return { field, status, photo, quantity, win, lib, scripts, emit, ui, open: () => button.click(),
        read: (code) => callback(code), release: () => release(),
        counts: () => ({ submissions, stops, starts, scans }) };
}
test('camera is visible on start; duplicate frames submit once after modal closes', async () => {
    const s = setup(); s.open(); await flush();
    s.read(' 7891000100103 '); s.read('7891000100103');
    assert.equal(s.field.value, '7891000100103');
    assert.equal(s.counts().submissions, 0);
    s.emit('hidden.bs.modal'); await flush();
    assert.deepEqual(s.counts(), { submissions: 1, stops: 1, starts: 1, scans: 0 });
});
test('closing during permission/start releases camera and ignores late reads', async () => {
    const s = setup({ delayed: true }); s.open(); await flush();
    s.ui.hide(); s.emit('hidden.bs.modal'); s.release(); await flush();
    s.read('123'); assert.equal(s.field.value, ''); assert.equal(s.counts().stops, 1);
    s.open(); await flush(); s.release(); await flush(); assert.equal(s.counts().starts, 2);
});
test('HTTP offers photo fallback and reads barcode without starting camera', async () => {
    const s = setup({ secure: false, action: 'preencher' }); s.open(); await flush();
    assert.match(s.status.textContent, /HTTPS/);
    s.photo.files = [{}]; s.photo.change(); await flush(); s.emit('hidden.bs.modal');
    assert.equal(s.counts().starts, 0); assert.equal(s.counts().scans, 1);
    assert.equal(s.field.value, '7891000100103'); assert.ok(s.field.focused);
});
test('photo waits for a pending camera start before scanning', async () => {
    const s = setup({ delayed: true }); s.open(); await flush();
    s.photo.files = [{}]; s.photo.change(); s.release(); await flush();
    assert.equal(s.counts().stops, 1); assert.equal(s.counts().scans, 1);
});
test('quantity receives focus only after the modal releases focus', async () => {
    const s = setup({ action: 'quantidade' }); s.open(); await flush(); s.read('123');
    assert.ok(!s.quantity.focused); s.emit('hidden.bs.modal');
    assert.ok(s.quantity.focused && s.quantity.selected); assert.equal(s.counts().submissions, 0);
});
test('failed library download can be retried by reopening', async () => {
    const s = setup({ library: false }); s.open(); await flush(); s.scripts[0].onerror(); await flush();
    assert.equal(s.status.dataset.tipo, 'erro'); s.ui.hide(); s.emit('hidden.bs.modal'); await flush();
    s.open(); await flush(); assert.equal(s.scripts.length, 2);
    s.win.__Html5QrcodeLibrary__ = s.lib; s.scripts[1].onload(); await flush();
    assert.equal(s.counts().starts, 1);
});
