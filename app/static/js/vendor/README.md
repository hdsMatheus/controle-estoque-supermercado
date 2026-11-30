# html5-qrcode

Biblioteca local html5-qrcode 2.3.8, com uma extensão pequena de configuração:
`new Html5Qrcode(id, { tryHarder: true })` encaminha a opção ao hint
`DecodeHintType.TRY_HARDER` do ZXing já incluído no bundle.

Sem essa opção, o comportamento original permanece. O leitor de fotos usa
`tryHarder: true` para examinar mais linhas da imagem; a câmera ao vivo mantém
o modo rápido. A alteração passa pelo construtor Html5Qrcode, pelo seletor de
decodificador e pelo adaptador ZXing. Ao atualizar o bundle, reaplicar essa
extensão ou substituir por uma opção equivalente da nova versão.

Regressão com o decodificador real, sem dependências adicionais:
`node --test tests/decoder.test.cjs`.
