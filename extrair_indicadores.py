#!/usr/bin/env python3
"""Extrai e confere indicadores de ISS e cota-parte do ICMS dos JSON SICONFI.

Não escolhe declaração retificadora/vigente: o SICONFI consultado nesta coleta
não forneceu metadado suficiente para afirmar isso. Essa condição fica explícita.
"""
import csv, json
from pathlib import Path
from decimal import Decimal

# Aceita tanto a execução dentro do workspace do GitHub Actions (dados_siconfi/brutos)
# quanto a execução após extrair o ZIP do artifact (brutos/).
if Path('dados_siconfi/brutos').is_dir():
    ROOT = Path('dados_siconfi/brutos')
    OUT = Path('dados_siconfi/indicadores')
elif Path('brutos').is_dir():
    ROOT = Path('brutos')
    OUT = Path('indicadores')
else:
    raise SystemExit('Não localizei a pasta brutos nem dados_siconfi/brutos. Execute na raiz do projeto ou do ZIP extraído.')

def load_rows(path):
    obj = json.loads(path.read_text(encoding='utf-8'))
    return obj.get('items', []) if isinstance(obj, dict) else (obj if isinstance(obj, list) else [])

def one(rows, annex, account, column):
    found = [r for r in rows if r.get('anexo') == annex and r.get('cod_conta') == account and r.get('coluna') == column]
    if len(found) != 1:
        return None, f'Esperado 1 registro; encontrados {len(found)} para {annex}/{account}/{column}'
    try:
        return Decimal(str(found[0]['valor'])).quantize(Decimal('0.01')), ''
    except Exception:
        return None, 'Valor ausente ou inválido'

def close(a, b):
    # None significa que não há dados suficientes para comparar.
    # False fica reservado para divergência numérica efetiva.
    if a is None or b is None:
        return None
    return abs(a - b) <= Decimal('0.01')

def status_conferencia(value):
    if value is True:
        return 'APROVADA'
    if value is False:
        return 'DIVERGENTE'
    return 'PENDENTE'

def main():
    files = list(ROOT.rglob('*.json'))
    rreo_files = [p for p in files if 'RREO_6_BIMESTRE' in str(p)]
    dca_files = [p for p in files if 'DCA_CONFERENCIA' in str(p)]
    if not rreo_files or not dca_files:
        raise SystemExit('Não localizei simultaneamente os JSON de RREO e DCA.')

    results = []
    # Pareia RREO e DCA pelo exercício E pelo código IBGE, nunca apenas pelo ano.
    def identity(rows):
        if not rows:
            return None, None
        first = rows[0]
        return str(first.get('exercicio', '')), str(first.get('cod_ibge', ''))

    dca_index = {}
    for dp in dca_files:
        dr = load_rows(dp)
        year_dca, ibge_dca = identity(dr)
        if year_dca and ibge_dca:
            key = (year_dca, ibge_dca)
            # Não escolhe silenciosamente entre arquivos duplicados.
            dca_index.setdefault(key, []).append((dp, dr))

    for rp in rreo_files:
        rr = load_rows(rp)
        if not rr:
            continue
        year_rreo, ibge_rreo = identity(rr)
        matches = dca_index.get((year_rreo, ibge_rreo), [])
        if len(matches) != 1:
            meta = rr[0]
            results.append({
                'municipio': meta.get('instituicao', ''),
                'codigo_ibge': ibge_rreo or '',
                'exercicio': year_rreo or '',
                'valores': {},
                'conferencias': {},
                'erros_extracao': {
                    'pareamento_DCA': f'Esperado exatamente 1 DCA para exercício/código IBGE; encontrados {len(matches)}.'
                },
                'situacao_declaracao': 'NAO_INFERIDA',
                'observacao': 'Indicadores não consolidados por ausência ou ambiguidade no pareamento RREO/DCA.'
            })
            continue

        dp, dr = matches[0]
        if not dr:
            continue
        meta = rr[0]
        mun = meta.get('instituicao', '')
        year = meta.get('exercicio', '')

        # Plano de contas por exercício: a estrutura mudou a partir de 2022.
        if int(year) <= 2021:
            conta_iss = 'RO1.1.1.8.02.3.0'
            conta_icms = 'RO1.7.2.8.01.1.0'
        else:
            conta_iss = 'RO1.1.1.4.51.1.0'
            conta_icms = 'RO1.7.2.1.50.0.0'

        specs = {
            'ISS_liquido_RREO_Anexo03_12_meses': (rr, 'RREO-Anexo 03', 'ISSLiquidoExcetoTransferenciasEFUNDEB', 'TOTAL (ÚLTIMOS 12 MESES)'),
            'ICMS_bruto_RREO_Anexo03_12_meses': (rr, 'RREO-Anexo 03', 'RREO3CotaParteDoICMS', 'TOTAL (ÚLTIMOS 12 MESES)'),
            'ISS_RREO_Anexo06_realizado': (rr, 'RREO-Anexo 06', 'RREO6ISS', 'RECEITAS REALIZADAS (a)'),
            'ICMS_apos_FUNDEB_RREO_Anexo06_realizado': (rr, 'RREO-Anexo 06', 'RREO6CotaParteDoICMS', 'RECEITAS REALIZADAS (a)'),
            'ISS_DCA_bruto': (dr, 'DCA-Anexo I-C', conta_iss, 'Receitas Brutas Realizadas'),
            'ISS_DCA_outras_deducoes': (dr, 'DCA-Anexo I-C', conta_iss, 'Outras Deduções da Receita'),
            'ICMS_DCA_bruto': (dr, 'DCA-Anexo I-C', conta_icms, 'Receitas Brutas Realizadas'),
            'ICMS_DCA_deducao_FUNDEB': (dr, 'DCA-Anexo I-C', conta_icms, 'Deduções - FUNDEB'),
        }

        vals = {}
        errors = {}
        for key, (rows, annex, account, column) in specs.items():
            vals[key], err = one(rows, annex, account, column)
            if err:
                errors[key] = err

        if vals.get('ISS_DCA_bruto') is not None:
            ded = vals.get('ISS_DCA_outras_deducoes')
            if ded is not None:
                vals['ISS_DCA_liquido_calculado'] = (vals['ISS_DCA_bruto'] - ded).quantize(Decimal('0.01'))
            else:
                # Ausência da rubrica não comprova que a dedução seja zero.
                vals['ISS_DCA_liquido_calculado'] = None
                vals['ISS_DCA_sem_registro_outras_deducoes'] = True
                errors['ISS_DCA_liquido_calculado'] = (
                    'Não calculado: outras deduções do ISS não foram localizadas na DCA.'
                )

        if vals.get('ICMS_DCA_bruto') is not None and vals.get('ICMS_DCA_deducao_FUNDEB') is not None:
            vals['ICMS_DCA_apos_FUNDEB_calculado'] = (
                vals['ICMS_DCA_bruto'] - vals['ICMS_DCA_deducao_FUNDEB']
            ).quantize(Decimal('0.01'))

        checks = {
            'ISS_RREO03_igual_RREO06': close(
                vals.get('ISS_liquido_RREO_Anexo03_12_meses'),
                vals.get('ISS_RREO_Anexo06_realizado')
            ),
            'ISS_RREO_igual_DCA_liquido': close(
                vals.get('ISS_liquido_RREO_Anexo03_12_meses'),
                vals.get('ISS_DCA_liquido_calculado')
            ),
            'ICMS_RREO03_igual_DCA_bruto': close(
                vals.get('ICMS_bruto_RREO_Anexo03_12_meses'),
                vals.get('ICMS_DCA_bruto')
            ),
            'ICMS_RREO06_igual_DCA_apos_FUNDEB': close(
                vals.get('ICMS_apos_FUNDEB_RREO_Anexo06_realizado'),
                vals.get('ICMS_DCA_apos_FUNDEB_calculado')
            ),
        }

        observacao = 'A coleta bruta não comprova que a declaração seja a versão vigente/retificada.'
        if vals.get('ISS_DCA_sem_registro_outras_deducoes'):
            observacao += (
                ' ISS líquido da DCA pendente: outras deduções não localizadas; '
                'ausência de registro não equivale a dedução zero.'
            )

        results.append({
            'municipio': mun,
            'codigo_ibge': meta.get('cod_ibge', ''),
            'exercicio': year,
            'valores': {k: (str(v) if v is not None else None) for k, v in vals.items()},
            'conferencias': checks,
            'erros_extracao': errors,
            'situacao_declaracao': 'NAO_INFERIDA',
            'observacao': observacao
        })

    if not results:
        raise SystemExit('Não foi possível montar nenhum conjunto RREO/DCA.')

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'indicadores_consolidados.json').write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8'
    )

    with (OUT / 'indicadores_consolidados.csv').open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow([
            'municipio', 'codigo_ibge', 'exercicio', 'indicador', 'valor',
            'status_conferencia', 'situacao_declaracao', 'observacao'
        ])
        for x in results:
            for k, v in x['valores'].items():
                status = 'EXTRAIDO' if v is not None else 'PENDENTE'
                w.writerow([
                    x['municipio'], x['codigo_ibge'], x['exercicio'],
                    k, v, status, x['situacao_declaracao'], x['observacao']
                ])
            for k, v in x['conferencias'].items():
                w.writerow([
                    x['municipio'], x['codigo_ibge'], x['exercicio'],
                    'CONFERENCIA_' + k, v, status_conferencia(v),
                    x['situacao_declaracao'], x['observacao']
                ])
            for k, v in x['erros_extracao'].items():
                w.writerow([
                    x['municipio'], x['codigo_ibge'], x['exercicio'],
                    'ERRO_' + k, v, 'PENDENTE',
                    x['situacao_declaracao'], x['observacao']
                ])

    print(json.dumps({
        'conjuntos_processados': len(results),
        'arquivo_csv': str(OUT / 'indicadores_consolidados.csv'),
        'situacao_declaracao': 'NAO_INFERIDA',
        'conferencias': results[0]['conferencias']
    }, ensure_ascii=False, indent=2))
    # Divergência não encerra como falha de transporte, mas fica registrada no CSV.

if __name__ == '__main__':
    main()
