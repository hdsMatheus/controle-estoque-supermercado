// Mantém a foto no aparelho. Tenta também orientações e recortes que ajudam
// leitores de barras quando o código não está no centro da fotografia.
window.lerFotoCodigo = async function (leitor, arquivo, continua = () => true) {
    let ultimoErro;
    try { return await leitor.scanFile(arquivo, false); }
    catch (erro) { ultimoErro = erro; }
    if (!continua()) return null;

    const url = URL.createObjectURL(arquivo);
    const imagem = new Image();
    try {
        await new Promise((resolve, reject) => {
            imagem.onload = resolve;
            imagem.onerror = () => reject(new Error('Não foi possível abrir a imagem. Use uma foto JPG ou PNG.'));
            imagem.src = url;
        });
        for (const angulo of [0, 90, 180, 270]) {
            if (!continua()) return null;
            const canvas = document.createElement('canvas');
            const escala = Math.min(1, 1600 / Math.max(imagem.naturalWidth, imagem.naturalHeight));
            const largura = Math.round(imagem.naturalWidth * escala);
            const altura = Math.round(imagem.naturalHeight * escala);
            canvas.width = angulo % 180 ? altura : largura;
            canvas.height = angulo % 180 ? largura : altura;
            const ctx = canvas.getContext('2d');
            if (!ctx) throw new Error('O navegador não conseguiu processar a foto.');
            ctx.fillStyle = '#fff';
            ctx.fillRect(0, 0, canvas.width, canvas.height);
            ctx.translate(canvas.width / 2, canvas.height / 2);
            ctx.rotate(angulo * Math.PI / 180);
            ctx.drawImage(imagem, -largura / 2, -altura / 2, largura, altura);

            // Faixas sobrepostas colocam códigos fora do centro nas linhas
            // que o decodificador de barras examina primeiro.
            for (const faixa of [null, 0, 0.25, 0.5]) {
                if (!continua()) return null;
                let tentativa = canvas;
                if (faixa !== null) {
                    tentativa = document.createElement('canvas');
                    tentativa.width = canvas.width;
                    tentativa.height = Math.max(1, Math.round(canvas.height / 2));
                    tentativa.getContext('2d').drawImage(canvas, 0, Math.round(canvas.height * faixa),
                        canvas.width, tentativa.height, 0, 0, tentativa.width, tentativa.height);
                }
                const blob = await new Promise((resolve) => tentativa.toBlob(resolve, 'image/png'));
                if (!blob) throw new Error('Não foi possível processar a foto. Tente uma imagem menor.');
                try {
                    return await leitor.scanFile(new File([blob], 'codigo.png', { type: 'image/png' }), false);
                } catch (erro) { ultimoErro = erro; }
            }
        }
        const erro = new Error('Não consegui reconhecer o código. Fotografe as barras inteiras com margem branca dos dois lados, sem reflexo e com foco.');
        erro.name = 'CodigoNaoEncontrado';
        erro.cause = ultimoErro;
        throw erro;
    } finally { URL.revokeObjectURL(url); }
};
