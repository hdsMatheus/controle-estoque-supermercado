# Controle de Estoque para Supermercado

Projeto da disciplina ECOT11A – Laboratório de Engenharia de Software I (UNIFEI).

- Aluno: Matheus Henrique de Souza (2024001320)
- Professor: Edvard
- Versão: 2.0 (entrega final, Aula 8)

**Sistema no ar:** https://estoque-supermercado.onrender.com
(plano gratuito: se estiver parado, o primeiro acesso leva cerca de 1 minuto para acordar)

**Código:** https://github.com/hdsMatheus/controle-estoque-supermercado

O sistema substitui as planilhas que o dono de um supermercado usava para controlar o estoque.
Dá para identificar produtos pelo código de barras, registrar entradas e saídas informando a
quantidade de uma vez, receber aviso de produto perto do vencimento ou abaixo do estoque mínimo
e consultar o histórico de tudo o que foi feito. A especificação completa está no documento de
software entregue junto com o projeto.

## Perfis de acesso

| O que dá para fazer                          | Dono | Gerente        | Funcionário |
|----------------------------------------------|:----:|:--------------:|:-----------:|
| Consultar produtos e ler código de barras    | sim  | sim            | sim         |
| Cadastrar e editar produtos                  | sim  | sim            | não         |
| Alterar preços (RN02)                        | sim  | não            | não         |
| Alterar estoque mínimo e antecedência (RN04) | sim  | não            | não         |
| Registrar entrada e saída (RF04)             | sim  | não            | não         |
| Cadastrar fornecedores (RF05)                | sim  | sim, sem excluir | não       |
| Ver alertas (RF02)                           | sim  | sim            | sim         |
| Relatórios (RF07)                            | sim  | sim            | não         |
| Usuários, LGPD e auditoria (RF08, RF09)      | sim  | não            | não         |

## Tecnologias

- Python 3.11 ou mais novo (testado no 3.12) com Flask 3.1
- SQLite via SQLAlchemy (dá para trocar por PostgreSQL mudando só a `DATABASE_URL`)
- Flask-Login, com senhas guardadas como hash do Werkzeug
- Templates Jinja2 com Bootstrap 5.3
- APScheduler para a verificação diária dos alertas (todo dia às 06:00)
- Flask-Mail para avisar o gerente por e-mail, com nova tentativa em caso de falha
- html5-qrcode 2.3.8 para ler o código de barras pela câmera
- pytest para os testes do sistema e o executor nativo do Node.js para os testes do leitor

## Como rodar

Precisa do Python 3.11 ou mais novo. O Node.js (18 ou mais novo) só é necessário para rodar os
testes do leitor pela câmera. Dentro da pasta do projeto:

```bash
python -m venv venv
.\venv\Scripts\activate          # no Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # no Linux/Mac: cp .env.example .env
python run.py
```

Depois é só abrir http://localhost:5000. Para abrir também pelo celular, com a câmera, use
`python run.py --celular` (veja "Usar pelo celular").

Sem configurar o SMTP no `.env`, o sistema funciona normalmente; os alertas só ficam marcados
como "Pendente" na tela de alertas, porque o e-mail não sai.

### Primeiro acesso

Com o banco vazio, o sistema abre a tela de primeiro acesso. A conta criada ali vira a do dono.

### Contas e senhas

- **Criar conta:** o botão na tela de login cria uma conta de funcionário, que só consulta.
  O dono pode mudar o perfil para gerente em Administração > Usuários, ou criar ele mesmo
  as contas por lá.
- **Esqueci minha senha:** com o e-mail (SMTP) configurado, a pessoa informa o usuário ou o
  e-mail e recebe um link para criar a senha nova. O link vale 1 hora e só funciona uma vez.
  Sem e-mail configurado, ou se o envio falhar, o pedido aparece para o dono em
  Administração > Usuários, e ele define a senha nova. Nos dois casos, ninguém troca a senha de
  outra pessoa sabendo apenas o login dela, e a tela responde igual exista o usuário ou não.
- **Se o dono esquecer a própria senha**, a troca é feita direto no servidor:

  ```bash
  flask --app run redefinir-senha admin
  ```

### Dados de exemplo

Para testar com dados prontos (50 produtos, fornecedores, movimentações e alertas):

```bash
python seed_db.py
```

O script **apaga** o que estiver no banco antes de popular. Os usuários criados são `admin`
(dono), `carlos.gerente` e `ana.func`, todos com a senha `123456`.

## Na nuvem (Render)

O arquivo `render.yaml` sobe o site e um banco PostgreSQL de uma vez, com HTTPS (a câmera do
celular funciona direto). No [Render](https://render.com), entre com a conta do GitHub e use
**New → Blueprint**, escolhendo este repositório. Depois do deploy, abra o endereço
`https://estoque-supermercado.onrender.com` (ou o que o Render mostrar) e crie a conta do dono
na tela de primeiro acesso.

Para o e-mail de senha (e os avisos de alerta) saírem: o plano gratuito do Render bloqueia
SMTP, então na nuvem o e-mail sai pela API do [Brevo](https://www.brevo.com) (gratuito, 300 por
dia). Crie a conta, confirme o seu e-mail como remetente e gere uma chave em
**SMTP & API → API Keys**. No Render, em **estoque-supermercado → Environment**, preencha
`BREVO_API_KEY` com a chave e `MAIL_USERNAME` com o e-mail confirmado no Brevo (é o remetente).
No computador, sem `BREVO_API_KEY`, o envio usa o SMTP do Gmail (`MAIL_USERNAME` e
`MAIL_PASSWORD` com uma senha de app do Google).

No plano gratuito, o site "dorme" depois de 15 minutos sem uso (o primeiro acesso demora cerca
de um minuto) e as fotos enviadas pelo cadastro somem quando ele reinicia; os dados ficam no banco.

## Código de barras

Há três jeitos de informar o código, em Produtos, Entrada/Saída e no cadastro de produto:

- **Leitor USB:** funciona sem configuração, porque se comporta como um teclado. O campo já fica
  selecionado ao abrir a tela.
- **Digitando** o número, quando o código estiver ilegível.
- **Câmera do celular:** o botão **Câmera** ao lado do campo abre a câmera traseira e lê o código
  (EAN-13, EAN-8, UPC e Code 128) com a biblioteca html5-qrcode, que vem dentro do projeto em
  `app/static/js/vendor`. Depois da leitura, a busca é feita sozinha; na entrada/saída o cursor
  vai para a quantidade.

Se o código existir, abre a ficha do produto; se não existir, abre o cadastro com o código já
preenchido (RS001).

### Usar pelo celular

O navegador do celular só libera a câmera em endereço `https://`. Para isso, com o celular e o
computador no mesmo Wi-Fi:

```bash
python run.py --celular
```

O terminal mostra o endereço para abrir no celular (por exemplo `https://192.168.0.10:5000`).
O certificado é gerado na hora pelo próprio Flask, então na primeira vez o celular avisa
"conexão não segura": toque em **Avançado → Continuar**. Se o Windows perguntar sobre o
firewall, permita o acesso na rede privada. Não é preciso publicar o sistema na internet.

Se a câmera não abrir (permissão negada ou endereço `http://`), use **Tirar foto do código**
na mesma janela: o celular tira a foto e o sistema lê o código nela.

## Testes

Os testes automáticos usam um banco próprio (`test.db`), criado e apagado a cada teste, e a
medição de desempenho usa um banco temporário. Nenhum deles mexe nos dados do `estoque.db`.

```bash
python -m pytest -v                 # 39 testes do sistema
node --test tests/                  # 12 testes do leitor pela câmera e por foto
python tests/medir_desempenho.py    # CT11: 30 leituras com 20.000 produtos cadastrados
```

| Caso | O que verifica                                                        | Como          | Arquivo                       |
|------|-----------------------------------------------------------------------|---------------|-------------------------------|
| CT01 | Páginas sem login redirecionam para o login                           | automático    | test_auth.py                  |
| CT02 | Senha errada é recusada e a certa libera o acesso                     | automático    | test_auth.py                  |
| CT03 | Código não cadastrado abre o cadastro preenchido                      | automático    | test_produtos.py              |
| CT04 | Código digitado à mão encontra o produto                              | automático    | test_produtos.py              |
| CT05 | Funcionário não consegue editar preço nem registrar saída             | automático    | test_movimentacoes.py         |
| CT06 | Entrada de 3 unidades com uma leitura, com usuário e hora local       | automático    | test_movimentacoes.py         |
| CT07 | Alertas de validade e de estoque mínimo são gerados                   | automático    | test_alertas.py               |
| CT08 | Antecedência de 0 dia é recusada                                      | automático    | test_alertas.py               |
| CT09 | Falha no e-mail fica registrada e é tentada de novo                   | automático    | test_alertas.py               |
| CT10 | Não existe rota para apagar alerta                                    | automático    | test_alertas.py               |
| CT11 | Cada leitura responde em até 2 s com 20.000 produtos                  | medição       | medir_desempenho.py           |
| CT12 | Exclusão de dados (LGPD) anonimiza a auditoria                        | automático    | test_lgpd.py                  |
| CT13 | Conta criada no login nasce como funcionário; login repetido é recusado | automático  | test_auth.py                  |
| CT14 | Pedido de senha nova só é atendido pelo dono                          | automático    | test_auth.py                  |
| CT15 | Exclusão de produto com e sem histórico; recadastro reativa           | automático    | test_produtos.py              |
| CT16 | Roteiro pelas telas, no computador e no celular, sem rolagem lateral  | manual        | –                             |
| CT17 | Leitura do código pela câmera e por foto                              | auto. e manual | camera, foto-codigo e decoder (.test.cjs) |
| CT18 | Link de senha por e-mail: vale 1 hora, uso único, mesma resposta para quem não existe, falha vira pedido ao dono | automático | test_senha_email.py, test_email_service.py |

Última execução (12/12/2026): 39 de 39 testes Python e 12 de 12 em JavaScript passando; no CT11,
média de 17 ms e máximo de 99 ms por leitura. Os roteiros manuais (CT16 e CT17) passaram no
Chrome e no Edge, no computador e com a tela de celular simulada. O link de senha (CT18) também
foi testado no site no ar, com o e-mail chegando pelo Brevo. Ainda falta repetir o roteiro no
Firefox e apontar a câmera de um celular de verdade para um produto.

## Estrutura

```
projeto/
├── app/
│   ├── __init__.py        criação do app, extensões e agendador
│   ├── models/            usuario, produto, fornecedor, movimentacao, alerta, auditoria, consentimento
│   ├── routes/            um blueprint por módulo (auth, produtos, movimentacoes, ...)
│   ├── services/          regras de negócio: alertas, notificação, relatórios, LGPD
│   ├── jobs/              verificação diária
│   ├── templates/         telas Jinja2
│   ├── static/            css, js, imagens e fotos dos produtos
│   └── utils/             decorators de permissão e funções auxiliares
├── tests/                 casos automáticos (pytest e node --test) e medição do CT11
├── config.py
├── run.py
├── seed_db.py
└── requirements.txt
```

## LGPD

- O consentimento de cada usuário é registrado com data e hora no cadastro (RF09).
- Quando um funcionário sai ou pede a exclusão, o dono usa "Excluir dados" na tela de usuários.
  Nome, login, e-mail e senha são apagados, e os registros de auditoria dessa pessoa passam a
  mostrar apenas um código anônimo, para não perder o histórico.
- Senhas nunca são guardadas em texto puro (RNF05).
- Alertas e auditoria só aceitam inserção; não há rota para editar nem apagar (RN05, RNF06).
