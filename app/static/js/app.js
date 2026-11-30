document.addEventListener('DOMContentLoaded', () => {
    // Leitor USB funciona como teclado, então basta o campo já estar com foco.
    // Só no computador: no celular o foco abriria o teclado em cima da tela.
    const temMouse = window.matchMedia('(pointer: fine)').matches;
    const campoCodigo = document.querySelector('input[name="codigo_barras"]');
    if (temMouse && campoCodigo && !document.querySelector('[autofocus]')) {
        campoCodigo.focus();
    }

    // Mensagens de sucesso/info somem sozinhas; erros ficam até o usuário fechar.
    document.querySelectorAll('.alert-success, .alert-info').forEach((el) => {
        setTimeout(() => bootstrap.Alert.getOrCreateInstance(el).close(), 5000);
    });

    // Confere se a senha e a confirmação batem antes de enviar.
    const form = document.querySelector('form[data-valida-senha]');
    if (form) {
        const senha = form.querySelector('[name="senha"]');
        const confirma = form.querySelector('[name="confirmar_senha"]');
        const conferir = () => {
            confirma.setCustomValidity(senha.value === confirma.value ? '' : 'As senhas não conferem.');
        };
        senha.addEventListener('input', conferir);
        confirma.addEventListener('input', conferir);
    }

    document.querySelectorAll('form').forEach((f) => {
        f.addEventListener('submit', (e) => {
            // Pede confirmação em ações que não dão para desfazer (data-confirma="mensagem").
            if (f.dataset.confirma && !confirm(f.dataset.confirma)) {
                e.preventDefault();
                return;
            }
            // Mostra que o envio começou e evita clique duplo.
            const botao = f.querySelector('[type="submit"]');
            if (botao && f.method === 'post') {
                botao.classList.add('enviando');
                botao.setAttribute('aria-busy', 'true');
            }
        });
    });
});

// Ao voltar pelo histórico o navegador restaura a página como estava; libera os botões.
window.addEventListener('pageshow', () => {
    document.querySelectorAll('.btn.enviando').forEach((b) => {
        b.classList.remove('enviando');
        b.removeAttribute('aria-busy');
    });
});
