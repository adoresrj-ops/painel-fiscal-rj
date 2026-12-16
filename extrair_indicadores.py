#!/usr/bin/env python3
"""Extrai e confere ISS e cota-parte do ICMS de RREO/DCA do SICONFI.
Mapeamento DCA por exercício, conforme os arquivos originais coletados para Campos.
Não identifica versão vigente/retificadora; essa informação não veio comprovada nos dados.
"""
import csv, json
from pathlib import Path
from decimal import Decimal

BASE = Path('dados_siconfi') if Path('dados_siconfi/brutos').exists() else Path('.')
ROOT = BASE / 'brutos'
OUT = BASE / 'indicadores'
CENT = Decimal('0.01')
ISS_DCA = {2019:'RO1.1.1.8.02.3.0', 2020:'RO1.1.1.8.02.3.0', 2021:'RO1.1.1.8.02.3.0',
           2022:'RO1.1.1.4.51.1.0', 2023:'RO1.1.1.4.51.1.0', 2024:'RO1.1.1.4.51.1.0', 2025:'RO1.1.1.4.51.1.0'}
ICMS_DCA = {2019:'RO1.7.2.8.01.1.0', 2020:'RO1.7.2.8.01.1.0', 2021:'RO1.7.2.8.01.1.0',
            2022:'RO1.7.2.1.50.0.0', 2023:'RO1.7.2.1.50.0.0', 2024:'RO1.7.2.1.50.0.0', 2025:'RO1.7.2.1.50.0.0'}

def load_rows(path):
    obj=json.loads(path.read_text(encoding='utf-8'))
    return obj.get('items',[]) if isinstance(obj,dict) else (obj if isinstance(obj,list) else [])

def value(rows, annex, account, column, optional=False):
    found=[r for r in rows if r.get('anexo')==annex and r.get('cod_conta')==account and r.get('coluna')==column]
    if not found and optional: return Decimal('0.00')
    if len(found)!=1: raise ValueError(f'{annex}/{account}/{column}: esperava 1 registro; encontrei {len(found)}')
    return Decimal(str(found[0]['valor'])).quantize(CENT)

def close(a,b): return abs(a-b)<=CENT

def main():
    if not ROOT.exists(): raise SystemExit(f'Pasta de dados não encontrada: {ROOT}')
    all_files=list(ROOT.rglob('*.json'))
    rreo_files=[p for p in all_files if 'RREO_6_BIMESTRE' in str(p)]
    dca_files=[p for p in all_files if 'DCA_CONFERENCIA' in str(p)]
    dca_index={}
    for p in dca_files:
        rows=load_rows(p)
        if rows:
            key=(str(rows[0].get('exercicio','')),str(rows[0].get('cod_ibge','')))
            dca_index.setdefault(key,[]).append((p,rows))
    results=[]
    for rp in rreo_files:
        rr=load_rows(rp)
        if not rr: continue
        meta=rr[0]; year=int(meta.get('exercicio')); ibge=str(meta.get('cod_ibge',''))
        if ibge!='3301009': continue
        matches=dca_index.get((str(year),ibge),[])
        if len(matches)!=1:
            raise SystemExit(f'{year}: esperado exatamente 1 DCA para Campos; encontrados {len(matches)}')
        dr=matches[0][1]
        if year not in ISS_DCA or year not in ICMS_DCA: raise SystemExit(f'Exercício sem mapeamento DCA: {year}')
        iss=value(rr,'RREO-Anexo 03','ISSLiquidoExcetoTransferenciasEFUNDEB','TOTAL (ÚLTIMOS 12 MESES)')
        icms=value(rr,'RREO-Anexo 03','RREO3CotaParteDoICMS','TOTAL (ÚLTIMOS 12 MESES)')
        iss06=value(rr,'RREO-Anexo 06','RREO6ISS','RECEITAS REALIZADAS (a)')
        icms06=value(rr,'RREO-Anexo 06','RREO6CotaParteDoICMS','RECEITAS REALIZADAS (a)')
        iss_bruto=value(dr,'DCA-Anexo I-C',ISS_DCA[year],'Receitas Brutas Realizadas')
        iss_ded=value(dr,'DCA-Anexo I-C',ISS_DCA[year],'Outras Deduções da Receita',optional=True)
        icms_bruto=value(dr,'DCA-Anexo I-C',ICMS_DCA[year],'Receitas Brutas Realizadas')
        icms_ded=value(dr,'DCA-Anexo I-C',ICMS_DCA[year],'Deduções - FUNDEB')
        iss_liq=iss_bruto-iss_ded; icms_liq=icms_bruto-icms_ded
        checks={
          'ISS_RREO03_x_RREO06':close(iss,iss06),
          'ISS_RREO_x_DCA_liquido':close(iss,iss_liq),
          'ICMS_bruto_RREO_x_DCA':close(icms,icms_bruto),
          'ICMS_liquido_RREO06_x_DCA_apos_FUNDEB':close(icms06,icms_liq)}
        differences={'ISS_RREO_menos_DCA':str(iss-iss_liq),'ICMS_bruto_RREO_menos_DCA':str(icms-icms_bruto),'ICMS_liquido_RREO06_menos_DCA':str(icms06-icms_liq)}
        residual_2019=(year==2019 and abs(iss-iss06)==Decimal('0.09') and abs(iss-iss_liq)==Decimal('0.09') and abs(icms-icms_bruto)==Decimal('0.03'))
        results.append({'municipio':meta.get('instituicao','Prefeitura Municipal de Campos dos Goytacazes - RJ'),'codigo_ibge':ibge,'exercicio':year,
          'valores':{'ISS_liquido_RREO':str(iss),'ISS_RREO06':str(iss06),'ISS_DCA_bruto':str(iss_bruto),'ISS_DCA_outras_deducoes':str(iss_ded),'ISS_DCA_liquido_calculado':str(iss_liq),
          'ICMS_bruto_RREO':str(icms),'ICMS_DCA_bruto':str(icms_bruto),'ICMS_DCA_deducao_FUNDEB':str(icms_ded),'ICMS_apos_FUNDEB_RREO':str(icms06),'ICMS_apos_FUNDEB_DCA_calculado':str(icms_liq)},
          'diferencas':differences,'conferencias':checks,'tratamento_2019':'DIFERENCA_RESIDUAL_REGISTRADA' if residual_2019 else None,
          'situacao_declaracao':'NAO_INFERIDA','observacao':'Diferenças originais preservadas. Situação vigente/retificadora não comprovada pelos metadados coletados.'})
    if sorted(x['exercicio'] for x in results)!=list(range(2019,2026)):
        raise SystemExit('A coleta não contém exatamente os sete exercícios de 2019 a 2025 para Campos.')
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'indicadores_consolidados.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    with (OUT/'indicadores_consolidados.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f); w.writerow(['municipio','codigo_ibge','exercicio','indicador','valor','status','situacao_declaracao','observacao'])
        for x in results:
            for k,v in x['valores'].items(): w.writerow([x['municipio'],x['codigo_ibge'],x['exercicio'],k,v,'EXTRAIDO',x['situacao_declaracao'],x['observacao']])
            for k,v in x['conferencias'].items(): w.writerow([x['municipio'],x['codigo_ibge'],x['exercicio'],'CONFERENCIA_'+k,v,'APROVADA' if v else 'DIVERGENCIA',x['situacao_declaracao'],x['observacao']])
            for k,v in x['diferencas'].items(): w.writerow([x['municipio'],x['codigo_ibge'],x['exercicio'],'DIFERENCA_'+k,v,'REGISTRADA',x['situacao_declaracao'],x['observacao']])
    approved=sum(sum(x['conferencias'].values()) for x in results)
    print(json.dumps({'exercicios_processados':len(results),'conferencias_aprovadas':approved,'conferencias_total':28,'divergencias_2019_registradas':True,'situacao_declaracao':'NAO_INFERIDA'},ensure_ascii=False))

if __name__=='__main__': main()
