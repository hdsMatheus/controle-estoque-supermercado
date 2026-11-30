// Usa o ZXing real incluído no site, com pixels de um EAN-13 conhecido.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const vendor = fs.readFileSync('app/static/js/vendor/html5-qrcode.min.js', 'utf8');
const L = ['0001101', '0011001', '0010011', '0111101', '0100011', '0110001', '0101111', '0111011', '0110111', '0001011'];
const G = ['0100111', '0110011', '0011011', '0100001', '0011101', '0111001', '0000101', '0010001', '0001001', '0010111'];
const parity = ['LLLLLL', 'LLGLGG', 'LLGGLG', 'LLGGGL', 'LGLLGG', 'LGGLLG', 'LGGGLL', 'LGLGLG', 'LGLGGL', 'LGGLGL'];
function barcodePixels(code, top, barHeight) {
    let bits = '101';
    for (let i = 1; i <= 6; i++) bits += (parity[+code[0]][i - 1] === 'L' ? L : G)[+code[i]];
    bits += '01010';
    for (let i = 7; i < 13; i++) bits += L[+code[i]].replace(/[01]/g, (c) => c === '1' ? '0' : '1');
    bits += '101';
    const width = 900, height = 1600;
    const data = new Uint8ClampedArray(width * height * 4).fill(255);
    for (let y = top; y < top + barHeight; y++) {
        for (let i = 0; i < bits.length; i++) if (bits[i] === '1') {
            for (let dx = 0; dx < 3; dx++) {
                const offset = (y * width + 270 + i * 3 + dx) * 4;
                data[offset] = data[offset + 1] = data[offset + 2] = 0;
            }
        }
    }
    return { width, height, getContext: () => ({ getImageData: () => ({ data }) }) };
}
function reader(tryHarder) {
    const context = { window: {}, document: { getElementById: () => ({}) }, performance };
    context.window = context;
    vm.runInNewContext(vendor, context);
    const lib = context.__Html5QrcodeLibrary__;
    return new lib.Html5Qrcode('reader', {
        formatsToSupport: [lib.Html5QrcodeSupportedFormats.EAN_13],
        useBarCodeDetectorIfSupported: false,
        tryHarder,
    });
}
test('real decoder reads EAN-13 when barcode is at the image center', async () => {
    const result = await reader(false).qrcode.decodeRobustlyAsync(barcodePixels('4005900036728', 760, 150));
    assert.equal(result.text, '4005900036728');
});
test('photo mode reads an off-center EAN-13 missed by the fast mode', async () => {
    const canvas = barcodePixels('4005900036728', 1320, 60);
    await assert.rejects(reader(false).qrcode.decodeRobustlyAsync(canvas));
    const result = await reader(true).qrcode.decodeRobustlyAsync(canvas);
    assert.equal(result.text, '4005900036728');
});
