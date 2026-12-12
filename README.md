# Painel Fiscal RJ

Painel público em desenvolvimento para acompanhamento das receitas dos 92 municípios do Estado do Rio de Janeiro.

## Conteúdo desta primeira publicação
- Interface inicial com seleção e busca de municípios;
- Exercícios de 2019 a 2025;
- Áreas reservadas para ISS, cota-parte do ICMS, evolução, ranking e Reforma Tributária/IBS;
- Avisos explícitos de que os dados oficiais ainda não foram integrados.

## Importante
Esta versão é apenas a interface inicial. Não contém uma carga de dados fiscais oficiais, nem integração automática com SICONFI. Os indicadores somente deverão ser apresentados como oficiais após implementação, teste e validação da coleta, dos códigos IBGE, das declarações vigentes/retificadas e das classificações contábeis.

## Publicação gratuita pelo GitHub Pages
1. No repositório, abra **Settings** > **Pages**.
2. Em **Build and deployment**, escolha **GitHub Actions** como Source.
3. O workflow deste repositório publica automaticamente o conteúdo quando houver um push na branch `main`.

## Próximas etapas técnicas
1. Validar os 92 códigos IBGE e a lista de municípios por fonte oficial.
2. Implementar coleta SICONFI e trilha de auditoria das declarações.
3. Testar ISS e cota-parte do ICMS por município/exercício, começando por Campos dos Goytacazes.
4. Integrar dados, séries históricas, ranking e comparações.
5. Desenvolver módulo IBS com distinção clara entre dados realizados, parâmetros oficiais e projeções.
