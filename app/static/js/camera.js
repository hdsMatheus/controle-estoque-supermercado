// Leitura de códigos de barras pela câmera e por foto (html5-qrcode).
(() => {
    const campos = document.querySelectorAll('input[data-camera]');
    const janelaEl = document.getElementById('janela-camera');
    if (!campos.length || !janelaEl) return;

    const status = janelaEl.querySelector('.camera-status');
    const foto = janelaEl.querySelector('#camera-foto');
    const janela = bootstrap.Modal.getOrCreateInstance(janelaEl);
    let campoAtual = null;
    let leitor = null;
    let leitorFoto = null;
    let carregando = null;
    let sessao = 0;
    let aberta = false;
    let resultadoAceito = false;
    let operacao = Promise.resolve();
    let aposFechar = null;

    // start(), stop() e scanFile() não podem disputar a mesma instância.
    function enfileirar(tarefa) {
        operacao = operacao.then(tarefa, tarefa);
        return operacao;
    }

    function carregarBiblioteca() {
        if (window.__Html5QrcodeLibrary__) return Promise.resolve(window.__Html5QrcodeLibrary__);
        if (!carregando) {
            carregando = new Promise((ok, erro) => {
                const script = document.createElement('script');
                script.src = janelaEl.dataset.biblioteca;
                script.onload = () => {
                    const lib = window.__Html5QrcodeLibrary__;
                    if (lib && lib.Html5Qrcode) ok(lib);
                    else {
                        carregando = null;
                        script.remove();
                        erro(new Error('Biblioteca de leitura inválida'));
                    }
                };
                script.onerror = () => {
                    carregando = null;
                    script.remove();
                    erro(new Error('Não foi possível carregar a biblioteca'));
                };
                document.head.appendChild(script);
            });
        }
        return carregando;
    }

    function avisar(texto, tipo = '') {
        status.textContent = texto;
        status.dataset.tipo = tipo;
    }

    async function pararCamera() {
        if (leitor && leitor.isScanning) await leitor.stop();
    }

    function criarLeitor(lib, tryHarder = false) {
        const F = lib.Html5QrcodeSupportedFormats;
        return new lib.Html5Qrcode('camera-video', {
            formatsToSupport: [F.EAN_13, F.EAN_8, F.UPC_A, F.UPC_E, F.CODE_128, F.CODE_39, F.ITF],
            experimentalFeatures: { useBarCodeDetectorIfSupported: true },
            verbose: false,
            tryHarder,
        });
    }

    function lido(texto, tentativa) {
        if (!aberta || tentativa !== sessao || resultadoAceito || !texto.trim()) return;
        resultadoAceito = true; // Vários quadros podem reconhecer o mesmo código.
        const campo = campoAtual;
        campo.value = texto.trim();
        campo.dispatchEvent(new Event('input', { bubbles: true }));
        campo.dispatchEvent(new Event('change', { bubbles: true }));
        // Aguarda o Bootstrap liberar o foco de dentro do modal.
        aposFechar = () => {
            if (campo.dataset.camera === 'enviar') campo.form.requestSubmit();
            else if (campo.dataset.camera === 'quantidade') {
                const qtd = document.getElementById('quantidade');
                if (qtd) { qtd.focus(); qtd.select(); }
            } else campo.focus();
        };
        // Vibração é opcional e alguns navegadores a bloqueiam.
        try { if (navigator.vibrate) navigator.vibrate(60); } catch (e) { /* sem vibração */ }
        janela.hide();
    }

    async function abrirCamera(tentativa) {
        if (!aberta || tentativa !== sessao) return;
        janelaEl.classList.remove('ao-vivo');
        avisar('Abrindo a câmera…');
        try {
            await pararCamera();
            let lib;
            try { lib = await carregarBiblioteca(); }
            catch (e) {
                if (aberta && tentativa === sessao) {
                    avisar('Não foi possível carregar o leitor. Feche e abra a câmera para tentar de novo.', 'erro');
                }
                return;
            }
            if (!aberta || tentativa !== sessao) return;
            leitor = leitor || criarLeitor(lib);
            if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
                avisar('A câmera ao vivo precisa de HTTPS. Inicie com "python run.py --celular" e abra o endereço https:// mostrado no terminal. Você também pode usar "Tirar foto do código".', 'aviso');
                return;
            }
            // A biblioteca mede clientWidth ao iniciar. display:none gera vídeo
            // e região de leitura com largura zero, impedindo o reconhecimento.
            janelaEl.classList.add('ao-vivo');
            await leitor.start(
                { facingMode: 'environment' },
                {
                    fps: 12,
                    qrbox: (w, h) => ({
                        width: Math.floor(Math.min(w, Math.max(50, Math.min(w * 0.9, 380)))),
                        height: Math.floor(Math.min(h, Math.max(50, Math.min(h * 0.45, 160)))),
                    }),
                    aspectRatio: 1.333,
                },
                (texto) => lido(texto, tentativa),
                () => { /* Quadro sem código: continua tentando. */ }
            );
            if (!aberta || tentativa !== sessao) { await pararCamera(); return; }
            avisar('Aponte para o código de barras, dentro do retângulo.');
        } catch (e) {
            if (!aberta || tentativa !== sessao) return;
            janelaEl.classList.remove('ao-vivo');
            avisar(/Permission|NotAllowed/i.test(String(e))
                ? 'O acesso à câmera foi negado. Libere a câmera nas configurações do navegador ou use "Tirar foto do código".'
                : 'Não foi possível iniciar a câmera. Verifique se outro aplicativo está usando a câmera ou use "Tirar foto do código".', 'erro');
        }
    }

    campos.forEach((campo) => {
        const botao = document.createElement('button');
        botao.type = 'button';
        botao.className = 'btn btn-outline-primary btn-camera';
        botao.setAttribute('aria-label', 'Ler código de barras com a câmera');
        botao.innerHTML = '<i class="bi bi-camera" aria-hidden="true"></i><span class="rotulo-camera"> Câmera</span>';
        botao.addEventListener('click', () => { campoAtual = campo; janela.show(); });
        (campo.closest('.leitor') || campo.parentElement).insertBefore(botao, campo.nextSibling);
    });

    janelaEl.addEventListener('shown.bs.modal', () => {
        aberta = true;
        resultadoAceito = false;
        const tentativa = ++sessao;
        enfileirar(() => abrirCamera(tentativa));
    });
    janelaEl.addEventListener('hide.bs.modal', () => {
        aberta = false;
        ++sessao; // Invalida leituras e pedidos de permissão ainda pendentes.
        enfileirar(pararCamera).catch(() => avisar('Não foi possível encerrar a câmera. Recarregue a página.', 'erro'));
    });
    janelaEl.addEventListener('hidden.bs.modal', () => {
        janelaEl.classList.remove('ao-vivo');
        foto.value = '';
        avisar('');
        const concluir = aposFechar;
        aposFechar = null;
        if (concluir) concluir();
    });

    foto.addEventListener('change', () => {
        const arquivo = foto.files && foto.files[0];
        if (!arquivo || !aberta || resultadoAceito) return;
        const tentativa = ++sessao;
        enfileirar(async () => {
            if (!aberta || tentativa !== sessao) return;
            avisar('Lendo a foto…');
            let etapa = 'preparar';
            try {
                const lib = await carregarBiblioteca();
                await pararCamera();
                if (!aberta || tentativa !== sessao) return;
                janelaEl.classList.remove('ao-vivo');
                leitorFoto = leitorFoto || criarLeitor(lib, true);
                etapa = 'ler';
                const texto = await window.lerFotoCodigo(leitorFoto, arquivo,
                    () => aberta && tentativa === sessao);
                if (texto) lido(texto, tentativa);
            } catch (e) {
                if (aberta && tentativa === sessao) {
                    avisar(etapa === 'preparar'
                        ? 'Não foi possível preparar o leitor. Feche a janela e tente novamente.'
                        : (e instanceof Error ? e.message : 'Não consegui reconhecer o código. Fotografe as barras inteiras, sem reflexo e com foco.'), 'erro');
                }
            } finally { foto.value = ''; }
        });
    });
})();
