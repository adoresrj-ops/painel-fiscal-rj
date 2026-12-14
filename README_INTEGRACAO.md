# Painel Fiscal RJ — arquivos de integração SICONFI

Este pacote acrescenta uma rotina de teste ao repositório do Painel Fiscal RJ. Ele não substitui nem altera o `index.html` publicado.

## Atenção: teste controlado, não integração homologada

A rotina preserva os arquivos brutos, parâmetros, URLs consultadas e hashes para auditoria. **A configuração inicial dos endpoints e filtros SICONFI ainda precisa ser confirmada contra a documentação vigente e testada.** Portanto, um resultado de execução não deve ser tratado automaticamente como dado oficial validado nem publicado no painel.

O coletor ainda não identifica sozinho qual declaração retificadora é a vigente e não classifica as rubricas de ISS e cota-parte do ICMS. Essa validação contábil é uma etapa posterior obrigatória. O RREO do 6º bimestre é apenas a primeira hipótese de fonte; a DCA foi incluída como conferência.

## Arquivos incluídos

- `.github/workflows/coleta-siconfi.yml`: execução manual pelo GitHub Actions; começa com um município e um exercício.
- `coletor_siconfi.py`: coleta bruta e gera manifesto JSON/CSV.
- `siconfi_config.json`: configuração inicial dos endpoints/filtros, ainda pendente de homologação.
- `requirements.txt`: bibliotecas necessárias.
- `Base_Painel_Fiscal_RJ_ISS_ICMS.xlsx`: planilha de trabalho com os 92 municípios.

## Como colocar no repositório

1. Extraia o ZIP no computador.
2. No repositório `adoresrj-ops/painel-fiscal-rj`, clique em **Adicionar arquivo > Enviar arquivos**.
3. Envie os arquivos e a pasta `.github` mantendo a estrutura. A pasta `.github` deve ficar na raiz do repositório, e dentro dela deve existir `workflows/coleta-siconfi.yml`.
4. Confirme o envio com **Commit changes**. Não apague `index.html`, `README.md`, `.gitignore` ou `páginas.yml`.

## Como executar o primeiro teste

1. No GitHub, abra a aba **Actions**.
2. Selecione **Teste de coleta SICONFI**.
3. Clique em **Run workflow**.
4. Mantenha inicialmente `Campos dos Goytacazes` e exercício `2025`.
5. Clique em **Run workflow** para iniciar.
6. Ao terminar, abra a execução e baixe o artefato `teste-siconfi-Campos dos Goytacazes-2025` (o nome pode aparecer normalizado pelo GitHub).

A execução consulta os códigos municipais na API oficial do IBGE e depois tenta a coleta configurada no SICONFI. Se a API rejeitar algum parâmetro, a execução poderá falhar; isso será útil para corrigirmos a configuração. Não altere os parâmetros por conta própria.

## Regras de segurança e qualidade

- A execução é manual; não há rotina diária ou automática agendada.
- Os dados coletados ficam como artefato do GitHub Actions por 14 dias, não são inseridos automaticamente no site.
- Não colocar tokens, senhas ou credenciais no repositório. As APIs previstas são de consulta pública.
- Não ampliar para os 92 municípios antes de validar endpoint, filtros, declarações retificadoras e rubricas em Campos dos Goytacazes.
- Período histórico pretendido: 2019–2025. O exercício de 2026 deve ficar separado até consolidação.
