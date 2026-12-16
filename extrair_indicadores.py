#!/usr/bin/env python3
"""Extrai e confere ISS e cota-parte do ICMS de Campos (IBGE 3301009), 2019-2025.
Usa o ano do diretório como chave para selecionar os códigos DCA.
Ausência da rubrica 'Outras Deduções da Receita' é tratada como zero somente
quando a rubrica não existe no demonstrativo daquele exercício.
Não identifica versão vigente/retificadora.
"""
import csv, json
from pathlib import Path
from decimal import Decimal

BASE = Path('dados_siconfi') if Path('dados_siconfi/brutos').exists() else Path('.')
ROOT = BASE / 'brutos'
OUT = BASE / 'indicadores'
IBGE = '3301009'
CENT = Decimal('0.01')
TOL_RESIDUAL = Decimal('0.10')
ISS_DCA = {
    2019: 'RO1.1.1.8.02.3.0', 2020: 'RO1.1.1.8.02.3.0', 2021: 'RO1.1.1.8.02.3.0',
    2022: 'RO1.1.1.4.51.1.0', 2023: 'RO1.1.1.4.51.1.0', 2024: 'RO1.1.1.4.51.1.0', 2025: 'RO1.1.1.4.51.1.0'
}
ICMS_DCA = {
    2019: 'RO1.7.2.8.01.1.0', 2020: 'RO1.7.2.8.01.1.0', 2021: 'RO1.7.2.8.01.1.0',
    2022: 'RO1.7.2.1.50.0.0', 2023: 'RO1.7.2.1.50.0.0', 2024: 'RO1.7.2.1.50.0.0', 2025: 'RO1.7.2.1.50.0.0'
}

def read_rows(path):
    obj = json.loads(path.read_text(encoding='utf-8'))
    return obj.get('items', []) if isinstance(obj, dict) else obj

def get_value(rows, annex, account, column, optional=False):
    found = [r for r in rows if r.get('anexo') == annex and r.get('cod_conta') == account and r.get('coluna') == column]
    if not found and optional:
        return Decimal('0.00')
    if len(found) != 1:
        raise ValueError(f'{annex}/{account}/{column}: esperado 1 registro; encontrados {len(found)}')
    return Decimal(str(found[0]['valor'])).quantize(CENT)

def status(diff):
    if abs(diff) <= CENT:
        return 'APROVADA'
    if abs(diff) <= TOL_RESIDUAL:
        return 'APROVADA_COM_DIFERENCA_RESIDUAL'
    return 'DIVERGENTE'

def one_file(folder, year):
    files = list(folder.glob('*.json'))
    if len(files) != 1:
        raise ValueError(f'{year}: esperado exatamente 1 JSON em {folder}; encontrados {len(files)}')
    return files[0]

def main():
    results=[]
    for year in range(2019, 2026):
        rp = one_file(ROOT/'RREO_6_BIMESTRE'/str(year), year)
        dp = one_file(ROOT/'DCA_CONFERENCIA'/str(year), year)
        rr, dr = read_rows(rp), read_rows(dp)
        if not rr or not dr:
            raise ValueError(f'{year}: demonstrativo sem registros')
        for label, rows in [('RREO', rr), ('DCA', dr)]:
            codes = {str(x.get('cod_ibge')) for x in rows if x.get('cod_ibge') is not None}
            if codes and codes != {IBGE}:
                raise ValueError(f'{year}: código IBGE inesperado no {label}: {codes}')
        iss_rreo = get_value(rr,'RREO-Anexo 03','ISSLiquidoExcetoTransferenciasEFUNDEB','TOTAL (ÚLTIMOS 12 MESES)')
        icms_bruto_rreo = get_value(rr,'RREO-Anexo 03','RREO3CotaParteDoICMS','TOTAL (ÚLTIMOS 12 MESES)')
        iss_rreo06 = get_value(rr,'RREO-Anexo 06','RREO6ISS','RECEITAS REALIZADAS (a)')
        icms_liq_rreo06 = get_value(rr,'RREO-Anexo 06','RREO6CotaParteDoICMS','RECEITAS REALIZADAS (a)')
        iss_code, icms_code = ISS_DCA[year], ICMS_DCA[year]
        iss_dca_bruto = get_value(dr,'DCA-Anexo I-C',iss_code,'Receitas Brutas Realizadas')
        iss_dca_ded = get_value(dr,'DCA-Anexo I-C',iss_code,'Outras Deduções da Receita',optional=True)
        icms_dca_bruto = get_value(dr,'DCA-Anexo I-C',icms_code,'Receitas Brutas Realizadas')
        icms_dca_fundeb = get_value(dr,'DCA-Anexo I-C',icms_code,'Deduções - FUNDEB')
        iss_dca_liq = iss_dca_bruto - iss_dca_ded
        icms_dca_liq = icms_dca_bruto - icms_dca_fundeb
        diffs = {
            'ISS_RREO03_menos_RREO06': iss_rreo - iss_rreo06,
            'ISS_RREO03_menos_DCA_liquido': iss_rreo - iss_dca_liq,
            'ICMS_bruto_RREO_menos_DCA': icms_bruto_rreo - icms_dca_bruto,
            'ICMS_liquido_RREO06_menos_DCA': icms_liq_rreo06 - icms_dca_liq,
        }
        checks = {k: status(v) for k,v in diffs.items()}
        results.append({
            'municipio':'Prefeitura Municipal de Campos dos Goytacazes - RJ','codigo_ibge':IBGE,'exercicio':year,
            'codigos_DCA_usados':{'ISS':iss_code,'ICMS':icms_code},
            'valores':{'ISS_liquido_RREO_Anexo03':str(iss_rreo),'ISS_RREO_Anexo06':str(iss_rreo06),
                'ISS_DCA_bruto':str(iss_dca_bruto),'ISS_DCA_outras_deducoes':str(iss_dca_ded),'ISS_DCA_liquido_calculado':str(iss_dca_liq),
                'ICMS_bruto_RREO_Anexo03':str(icms_bruto_rreo),'ICMS_DCA_bruto':str(icms_dca_bruto),
                'ICMS_DCA_deducao_FUNDEB':str(icms_dca_fundeb),'ICMS_apos_FUNDEB_RREO_Anexo06':str(icms_liq_rreo06),
                'ICMS_apos_FUNDEB_DCA_calculado':str(icms_dca_liq)},
            'diferencas':{k:str(v) for k,v in diffs.items()},'conferencias':checks,
            'situacao_declaracao':'NAO_INFERIDA',
            'observacao':'A coleta não comprova versão vigente/retificadora. Diferenças até R$ 0,10 são sinalizadas como residuais, sem alterar os valores originais.'
        })
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'indicadores_consolidados.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    with (OUT/'indicadores_consolidados.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f); w.writerow(['municipio','codigo_ibge','exercicio','indicador','valor','status','situacao_declaracao'])
        for x in results:
            for k,v in x['valores'].items(): w.writerow([x['municipio'],IBGE,x['exercicio'],k,v,'EXTRAIDO','NAO_INFERIDA'])
            for k,v in x['diferencas'].items(): w.writerow([x['municipio'],IBGE,x['exercicio'],'DIF_'+k,v,x['conferencias'][k],'NAO_INFERIDA'])
    counts={s:sum(1 for x in results for v in x['conferencias'].values() if v==s) for s in ['APROVADA','APROVADA_COM_DIFERENCA_RESIDUAL','DIVERGENTE']}
    print(json.dumps({'exercicios_processados':len(results),'conferencias':28,'resultado':counts},ensure_ascii=False))

if __name__=='__main__':
    main()
