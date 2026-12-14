# Atualização do coletor — Painel Fiscal RJ

## O que muda
- Acrescenta `extrair_indicadores.py`, que lê os JSON brutos do RREO e da DCA.
- Gera CSV e JSON consolidados com ISS, cota-parte bruta do ICMS, deduções e conferências entre demonstrativos.
- Atualiza o fluxo do GitHub Actions para executar a extração após a coleta e incluir os resultados no artefato.

## Limitação importante
A situação da declaração (original/retificadora/vigente) permanece como `NAO_INFERIDA`. Não publicar os indicadores como definitivos até validar a seleção da declaração vigente no SICONFI. A rotina também não deve ser ampliada automaticamente para os 92 municípios antes de testar amostras e confirmar a estrutura dos dados em todos os exercícios.

## Como instalar sem mexer no site
No repositório `adoresrj-ops/painel-fiscal-rj`:
1. Abra **Add file > Upload files**.
2. Envie `extrair_indicadores.py` para a raiz do repositório.
3. Envie o arquivo `.github/workflows/coleta-siconfi.yml` mantendo exatamente esse caminho.
4. Se o GitHub perguntar sobre substituir o fluxo existente, confirme a substituição do mesmo arquivo.
5. Não envie novamente `index.html`, `README.md` nem a planilha-base nesta etapa.
6. Faça o commit diretamente na branch `main`.

Depois, execute manualmente o fluxo para Campos dos Goytacazes, exercício 2025. O artefato deve conter `dados_siconfi/indicadores/indicadores_consolidados.csv` e `.json`.

## Critério de aceitação do teste
As quatro conferências de ISS e ICMS devem constar como `true`/`APROVADA` para Campos/2025. Se houver divergência, ausência de rubrica ou erro de extração, interromper a expansão e revisar o mapeamento. O sucesso do workflow, isoladamente, não significa que os valores estejam homologados.
