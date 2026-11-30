const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('app/static/js/foto-codigo.js', 'utf8');
function setup() {
    const rotations = [], crops = [];
    let revoked = 0;
    class FakeFile { constructor(parts, name, options) { this.name = name; this.type = options.type; } }
    class FakeImage {
        naturalWidth = 4000; naturalHeight = 3000;
        set src(value) { this.onload(); }
    }
    const window = {};
    vm.runInNewContext(source, { window, Image: FakeImage, File: FakeFile, Error,
        URL: { createObjectURL: () => 'blob:foto', revokeObjectURL() { revoked++; } },
        document: { createElement() {
            return { width: 0, height: 0, toBlob(fn) { fn({}); }, getContext() {
                return { fillRect() {}, translate() {}, rotate(a) { rotations.push(a); },
                    drawImage(...args) { crops.push(args); } };
            } };
        } } });
    return { decode: window.lerFotoCodigo, rotations, crops, revoked: () => revoked };
}
test('original readable photo is used without transformations', async () => {
    const s = setup(); const original = {};
    assert.equal(await s.decode({ scanFile: async (file) => { assert.equal(file, original); return '123'; } }, original), '123');
    assert.equal(s.rotations.length, 0);
});
test('tries scaled images, overlapping crops and rotation after decode failures', async () => {
    const s = setup(); let attempts = 0;
    const text = await s.decode({ scanFile: async () => {
        if (++attempts < 6) throw 'NotFoundException';
        return '7891000100103';
    } }, {});
    assert.equal(text, '7891000100103');
    assert.equal(attempts, 6);
    assert.deepEqual(s.rotations, [0, Math.PI / 2]);
    assert.ok(s.crops.some((args) => args.length === 9));
    assert.equal(s.revoked(), 1);
});
test('closing the modal cancels retries and releases the image URL', async () => {
    const s = setup(); let active = true, attempts = 0;
    const result = await s.decode({ scanFile: async () => {
        if (++attempts === 2) active = false;
        throw 'NotFoundException';
    } }, {}, () => active);
    assert.equal(result, null); assert.equal(attempts, 2); assert.equal(s.revoked(), 1);
});
test('unreadable photo has a specific error after bounded retries', async () => {
    const s = setup(); let attempts = 0;
    await assert.rejects(s.decode({ scanFile: async () => { attempts++; throw 'NotFoundException'; } }, {}),
        { name: 'CodigoNaoEncontrado' });
    assert.equal(attempts, 17); assert.equal(s.revoked(), 1);
});
