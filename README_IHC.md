# Conversor de Imagens — conceitos de IHC aplicados

Como abrir: dois cliques em `ConversorDeImagens.exe` (não precisa de Python).
Se preferir o código: `Abrir Conversor.bat` (precisa de Python + Pillow).

## 10 heurísticas de Nielsen

| # | Heurística | Onde aparece no app |
|---|---|---|
| 1 | Visibilidade do estado do sistema | Barra de progresso + contador "3 de 6"; cada linha mostra `· Na fila` → `⏳ Convertendo...` → `✓ arquivo.png` ou `✗ motivo`; o título da janela mostra `3/6`; cursor de "ocupado"; **resumo antes de clicar** ("Vai criar 6 arquivo(s) PNG, na mesma pasta…"). |
| 2 | Correspondência com o mundo real | Linguagem de usuário, não de programador: "Salvar em", "Tirar da lista", "Lixeira". Cada formato tem uma dica simples ("PNG: sem perda de qualidade e aceita fundo transparente"). Slider de qualidade com "menor arquivo ← → melhor imagem". |
| 3 | Controle e liberdade do usuário | **Cancelar** durante a conversão (botão vira "Cancelar", ou `Esc`); **Desfazer** manda o que foi criado pra Lixeira; "Tirar da lista" não apaga o arquivo do computador; fechar no meio da conversão pede confirmação. |
| 4 | Consistência e padrões | Botão principal sempre roxo, no canto inferior direito; ações secundárias sempre cinza; mesmo vocabulário em todas as mensagens; atalhos padrão do Windows (`Ctrl+O`, `Ctrl+A`, `Delete`, `F1`). |
| 5 | Prevenção de erros | O botão Converter fica desabilitado sem imagens; **nunca sobrescreve** (cria `nome (1).png`); não reconverte o que já foi convertido; avisa quando a imagem já está no formato escolhido; avisa se falta escolher a pasta; controles travam durante a conversão. |
| 6 | Reconhecer em vez de lembrar | Estado vazio explica o que fazer; tooltips (com o atalho) nos botões; menu de clique direito na lista; duplo clique no ✗ mostra o motivo, no ✓ mostra o arquivo. |
| 7 | Flexibilidade e eficiência | Atalhos de teclado; arrastar e soltar; abrir imagens pelo "Abrir com…" (argumento de linha de comando); **lembra suas escolhas** (formato, qualidade, pasta) entre uma abertura e outra. |
| 8 | Design estético e minimalista | **Divulgação progressiva**: o slider de qualidade só aparece pra JPG/WEBP, a opção "juntar em um PDF" só aparece pra PDF, o campo de pasta só aparece em "Outra pasta". |
| 9 | Ajudar a reconhecer e corrigir erros | Mensagens em português simples, dizendo o que fazer ("Sem permissão pra salvar nessa pasta. Escolha outra pasta."), com o detalhe técnico guardado no duplo clique. Depois de um erro, "Converter" tenta **só as que falharam**. |
| 10 | Ajuda e documentação | Botão **? Ajuda (F1)** com passo a passo e lista de atalhos. |

## Outros conceitos

- **Lei de Fitts** (alvo grande e fácil de acertar): botão Converter grande, no fim do fluxo de leitura; a faixa "clique aqui pra escolher" é um alvo largo; botões com bastante espaçamento.
- **Lei de Hick** (menos escolhas, decisão mais rápida): só aparecem as opções que fazem sentido pro formato escolhido.
- **Gestalt (proximidade e região comum)**: ações da lista juntas numa barra; opções num painel; resultado e ações pós-conversão juntos no rodapé.
- **Affordance e feedback**: botões com cara de botão e hover; cursor de mãozinha; confirmação visual imediata em cada ação.
- **Acessibilidade**: contraste de texto ≥ 4,5:1 (WCAG AA, medido por script: o pior par ficou em 4,58); o estado nunca depende só de cor (ícone ✓/✗/⏳ + texto + cor); anel de foco visível nos botões; tudo acessível pelo teclado (`Tab`, `Enter`, `Esc`, atalhos).
- **As 8 regras de ouro de Shneiderman**: atalhos para usuário experiente, feedback informativo, fechamento de diálogo (mensagem clara de "Pronto"), prevenção de erros, reversão fácil de ações (Desfazer), sensação de controle e redução da carga de memória curta — cobertas pelos itens acima.

## O que foi testado de verdade

47 verificações automáticas na interface real (converte, cancela e desfaz de verdade, em arquivos de teste): estado vazio, resumo, divulgação progressiva, erro amigável, "tentar só as que falharam", não duplicar, Desfazer (formatos e PDF junto), Cancelar no meio de 20 imagens grandes, `Ctrl+A`, `Delete`, janela de ajuda e contraste das cores.

## O que NÃO foi testado

- Arrastar e soltar (precisa de `pip install tkinterdnd2`; sem ele o app usa só os botões).
- `Ctrl+Enter` e `Esc` por tecla de verdade (o cancelar foi testado chamando a função).
- A aparência dos tooltips (dicas ao passar o mouse).
- O menu de clique direito e o duplo clique nas linhas (o código existe, mas não cliquei neles).
- O fluxo completo clicando com o mouse dentro do `.exe`: o `.exe` foi só aberto e a janela conferida. A conversão em si foi testada no mesmo código rodando pelo Python.
- Teste de uso com pessoas reais. IHC de verdade pede isso: se for trabalho de faculdade, vale pedir pra 3 a 5 pessoas converterem uma imagem e anotar onde travaram.
