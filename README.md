# Tarefas RS

Painel de tarefas da Ricardo Scharff Assessoria Contábil, para Windows 10 e 11.

## Instalar

1. Abra **Releases**, na lateral direita desta página.
2. Baixe o arquivo `Instalador-TarefasRS-….exe` da versão mais recente.
3. Dê dois cliques e clique em **Instalar**.

O programa se atualiza sozinho ao abrir, ou depois de 10 minutos sem uso. Se você estiver no meio de algo, ele só mostra um botão dourado no menu lateral.

## Onde ficam os dados

As tarefas ficam só no computador, em `%APPDATA%\TarefasRS`. Nada é enviado para este repositório.
O diário de bordo em PDF vai para `Documentos\Diário de Bordo`.

## Lançar uma versão nova

1. Mude `VERSAO` em `tarefas_rs.py` e abra um pull request.
2. O GitHub gera o instalador e testa em um Windows de verdade.
3. Ao clicar em **Merge**, ele publica a Release. Os computadores se atualizam a partir dela.

## Arquivos

- `tarefas_rs.py`: programa (banco de dados, PDF, janela e atualização)
- `web/`: a tela
- `instalador/`: o que gera o instalador do Windows
- `abrir.bat`: abre pelo código, em um PC com Python

Usa a fonte Inter (licença OFL) e a biblioteca jsPDF (licença MIT).
