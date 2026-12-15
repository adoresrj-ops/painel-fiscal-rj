# Painel Fiscal de Campos dos Goytacazes — coleta histórica

## Objetivo desta etapa
Executar uma coleta única, restrita à Prefeitura Municipal de Campos dos Goytacazes (código IBGE 3301009), para os exercícios de 2019 a 2025. São consultados o RREO do 6º bimestre e a DCA. Os arquivos JSON brutos são preservados e o extrator gera indicadores e conferências.

## Arquivos
- `Base_Campos_Goytacazes.xlsx`: cadastro reduzido a Campos, com código IBGE preenchido.
- `coletor_siconfi.py`: coleta os demonstrativos oficiais e preserva os retornos brutos.
- `siconfi_config.json`: define os endpoints e parâmetros do RREO/DCA.
- `extrair_indicadores.py`: extrai ISS e ICMS, pareando RREO/DCA por exercício e código IBGE.
- `.github/workflows/coleta-campos-historico.yml`: workflow manual para coletar os sete exercícios.

## Como executar no GitHub
1. Enviar os arquivos deste pacote para a raiz do repositório, mantendo a pasta `.github/workflows/`.
2. No GitHub, abrir **Actions**.
3. Selecionar **Coleta histórica - Campos dos Goytacazes**.
4. Clicar em **Run workflow** e manter o padrão `2019 2020 2021 2022 2023 2024 2025`.
5. Após a conclusão, abrir a execução e baixar o artefato `siconfi-campos-historico-2019-2025`.

## Limites e controles
- O coletor consulta somente Campos; não consulta os outros municípios.
- A coleta bruta não comprova, por si só, que cada arquivo corresponda à declaração vigente/retificada. O manifesto mantém `situacao_declaracao=NAO_INFERIDA` até cruzamento com a consulta pública de declarações.
- Se houver ausência ou mais de um arquivo RREO/DCA para a mesma identidade (exercício + código IBGE), o extrator registra a pendência em vez de escolher silenciosamente.
- Os valores de ICMS bruto, dedução FUNDEB e valor após FUNDEB são mantidos separados.
- O resultado desta etapa ainda precisa de revisão antes de alimentar o painel público.

## Fonte e metodologia
Fonte: API de Dados Abertos do SICONFI/Tesouro Nacional. Unidade consultada: Prefeitura Municipal de Campos dos Goytacazes, código IBGE 3301009. Demonstrativos: RREO (6º bimestre) e DCA. Não incluir Câmara Municipal ou outros órgãos individualizados.
