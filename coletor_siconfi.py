#!/usr/bin/env python3
"""Coletor auditável SICONFI para o Painel Fiscal RJ.

O coletor não interpreta rubricas por aproximação: baixa declarações conforme
configuração explícita, preserva o JSON bruto e gera manifesto de cobertura.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, logging, os, re, sys, time, unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE = os.getenv('SICONFI_BASE_URL', 'https://apidatalake.tesouro.gov.br/ords/siconfi/tt').rstrip('/') + '/'
OUT = Path(os.getenv('PAINEL_OUTPUT', 'dados_siconfi'))
TIMEOUT = int(os.getenv('HTTP_TIMEOUT', '60'))
LOG = logging.getLogger('painel_fiscal_rj')


def session() -> requests.Session:
    s = requests.Session()
    retry = Retry(total=4, connect=4, read=4, backoff_factor=1.2,
                  status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=frozenset(['GET']))
    s.mount('https://', HTTPAdapter(max_retries=retry, pool_connections=8, pool_maxsize=8))
    s.headers.update({'Accept': 'application/json', 'User-Agent': 'PainelFiscalRJ/0.2 (consulta publica)'})
    return s

S = session()


def stamp() -> str:
    return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')


def safe_name(value: str) -> str:
    return re.sub(r'[^A-Za-z0-9_.-]+', '_', str(value)).strip('_')[:100]


def read_config(path: Path) -> dict:
    cfg = json.loads(path.read_text(encoding='utf-8'))
    if not cfg.get('reports'):
        raise ValueError('A configuração precisa conter pelo menos um relatório em reports.')
    return cfg


def read_municipalities(path: Path) -> list[dict[str, str]]:
    # Aceita a aba Municipios_RJ da planilha de base.
    try:
        import openpyxl
    except ImportError as e:
        raise RuntimeError('Instale openpyxl para ler a planilha de municípios.') from e
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    if 'Municipios_RJ' not in wb.sheetnames:
        raise ValueError('A planilha não contém a aba Municipios_RJ.')
    ws = wb['Municipios_RJ']
    rows = list(ws.iter_rows(values_only=True))
    header = [str(x or '').strip().lower() for x in rows[0]]
    name_idx = next((i for i,x in enumerate(header) if 'município' in x or 'municipio' in x), None)
    code_idx = next((i for i,x in enumerate(header) if 'ibge' in x), None)
    if name_idx is None or code_idx is None:
        raise ValueError('Não localizei as colunas Município e Código IBGE.')
    out=[]
    for row in rows[1:]:
        if not row or name_idx >= len(row) or not row[name_idx]:
            continue
        name=str(row[name_idx]).strip()
        code = '' if code_idx >= len(row) or row[code_idx] is None else re.sub(r'\D','',str(row[code_idx]))
        out.append({'municipio':name, 'codigo_ibge':code})
    return out


def render_params(template: dict[str, Any], year: int, mun: dict[str,str], report: dict) -> dict[str,Any]:
    values={'ano':year, 'codigo_ibge':mun['codigo_ibge'], 'municipio':mun['municipio'],
            'periodo':report.get('periodo',6), 'tipo':report.get('tipo','')}
    def sub(v):
        if isinstance(v,str):
            return v.format(**values)
        if isinstance(v,list): return [sub(x) for x in v]
        if isinstance(v,dict): return {k:sub(x) for k,x in v.items()}
        return v
    return sub(template)


def extract_items(payload: Any) -> list:
    if isinstance(payload,list): return payload
    if isinstance(payload,dict):
        for k in ('items','Items','data','dados','result'):
            if isinstance(payload.get(k),list): return payload[k]
    return []


def get_json(endpoint: str, params: dict, max_pages: int=30) -> tuple[Any,list[str]]:
    url=urljoin(BASE, endpoint.lstrip('/'))
    all_items=[]; urls=[]; first_payload=None; page=0
    while url and page < max_pages:
        page += 1
        r=S.get(url, params=params if page==1 else None, timeout=TIMEOUT)
        urls.append(r.url); r.raise_for_status()
        try: payload=r.json()
        except ValueError as e: raise RuntimeError(f'Resposta não JSON em {r.url}: {r.text[:300]}') from e
        if first_payload is None: first_payload=payload
        items=extract_items(payload)
        if items:
            all_items.extend(items)
            nxt=(payload.get('next') or payload.get('next_page') or payload.get('nextPage')) if isinstance(payload,dict) else None
            if nxt:
                url=urljoin(r.url,str(nxt)); params={}
            else: url=''
        else:
            # Resposta sem estrutura paginada: preserva integralmente e encerra.
            url=''
    if page >= max_pages and url:
        raise RuntimeError(f'Limite de paginação ({max_pages}) atingido; resposta pode estar incompleta.')
    if all_items:
        return {'items':all_items,'_original_first_page':first_payload}, urls
    return first_payload, urls


def write_json(path: Path, obj: Any):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str),encoding='utf-8')


def run_one(mun:dict, year:int, report:dict, cfg:dict) -> dict:
    report_name=report['name']; endpoint=report['endpoint']
    params=render_params(report.get('params',{}),year,mun,report)
    if not mun['codigo_ibge']:
        return {'municipio':mun['municipio'],'codigo_ibge':'','exercicio':year,'relatorio':report_name,'status':'PENDENTE_CODIGO_IBGE','registros':0}
    try:
        payload, urls=get_json(endpoint,params,int(cfg.get('max_pages',30)))
        collected=stamp()
        folder=OUT/'brutos'/safe_name(report_name)/str(year)
        filename=f"{safe_name(mun['codigo_ibge'])}_{safe_name(mun['municipio'])}_{collected}.json"
        target=folder/filename; write_json(target,payload)
        digest=hashlib.sha256(target.read_bytes()).hexdigest()
        return {'municipio':mun['municipio'],'codigo_ibge':mun['codigo_ibge'],'exercicio':year,
                'relatorio':report_name,'status':'BAIXADO','registros':len(extract_items(payload)),
                'arquivo':str(target),'sha256':digest,'data_coleta_utc':collected,
                'urls_consultadas':urls,'parametros':params,'situacao_declaracao':'NAO_INFERIDA',
                'observacao':'Baixa bruta; não equivale à validação da versão vigente nem à classificação de rubricas.'}
    except Exception as e:
        return {'municipio':mun['municipio'],'codigo_ibge':mun['codigo_ibge'],'exercicio':year,
                'relatorio':report_name,'status':'ERRO','registros':0,'erro':str(e),'parametros':params}



def normalize_name(value: str) -> str:
    value = unicodedata.normalize('NFKD', str(value))
    value = ''.join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]', '', value.lower())


def enrich_ibge_codes(planilha: Path) -> None:
    """Consulta a API oficial de Localidades do IBGE e grava cópia enriquecida."""
    try:
        import openpyxl
    except ImportError as e:
        raise RuntimeError('Instale openpyxl para atualizar a planilha.') from e
    url = 'https://servicodados.ibge.gov.br/api/v1/localidades/estados/RJ/municipios'
    response = S.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list) or len(payload) != 92:
        raise RuntimeError(f'API do IBGE retornou {len(payload) if isinstance(payload,list) else "resposta inválida"}; esperados 92 municípios.')
    official = {normalize_name(item['nome']): str(item['id']) for item in payload}
    wb = openpyxl.load_workbook(planilha)
    if 'Municipios_RJ' not in wb.sheetnames or 'Dados_ISS_ICMS' not in wb.sheetnames:
        raise RuntimeError('A planilha precisa conter as abas Municipios_RJ e Dados_ISS_ICMS.')
    ws = wb['Municipios_RJ']
    headers = {str(c.value).strip().lower(): c.column for c in ws[1] if c.value}
    name_col = next((v for k,v in headers.items() if 'município' in k or 'municipio' in k), None)
    code_col = next((v for k,v in headers.items() if 'ibge' in k), None)
    status_col = next((v for k,v in headers.items() if 'status' in k), None)
    if not name_col or not code_col:
        raise RuntimeError('Colunas Município/Código IBGE não localizadas.')
    missing=[]
    for row in range(2, ws.max_row+1):
        name = ws.cell(row, name_col).value
        if not name: continue
        code = official.get(normalize_name(name))
        if not code:
            missing.append(str(name)); continue
        cell=ws.cell(row, code_col); cell.value=code; cell.number_format='@'
        if status_col: ws.cell(row,status_col).value='Validado via API IBGE'
    if missing:
        raise RuntimeError('Municípios sem correspondência na API do IBGE: '+', '.join(missing))
    # Replica o identificador na base longa para facilitar auditoria e filtros.
    data=wb['Dados_ISS_ICMS']
    data_headers={str(c.value).strip().lower():c.column for c in data[1] if c.value}
    d_name=next((v for k,v in data_headers.items() if k in ('município','municipio')),None)
    d_code=next((v for k,v in data_headers.items() if 'ibge' in k),None)
    if d_name and d_code:
        lookup={normalize_name(ws.cell(r,name_col).value):str(ws.cell(r,code_col).value) for r in range(2,ws.max_row+1) if ws.cell(r,name_col).value}
        for r in range(2,data.max_row+1):
            nm=data.cell(r,d_name).value
            if nm and normalize_name(nm) in lookup:
                c=data.cell(r,d_code); c.value=lookup[normalize_name(nm)]; c.number_format='@'
    output=planilha.with_name(planilha.stem+'_com_codigos_IBGE'+planilha.suffix)
    wb.save(output)
    LOG.info('Planilha enriquecida salva em %s; 92 códigos conferidos na API do IBGE.',output)

def main():
    ap=argparse.ArgumentParser(description='Coleta auditável de declarações SICONFI')
    ap.add_argument('--planilha',default='Base_Painel_Fiscal_RJ_ISS_ICMS.xlsx')
    ap.add_argument('--config',default='siconfi_config.json')
    ap.add_argument('--anos',nargs='*',type=int,default=list(range(2019,2026)))
    ap.add_argument('--workers',type=int,default=3)
    ap.add_argument('--limite',type=int,default=0,help='Limita municípios para teste (0=todos)')
    ap.add_argument('--municipio',default='',help='Filtra um município pelo nome (ex.: Campos dos Goytacazes)')
    ap.add_argument('--validar-cadastro',action='store_true',help='Somente valida preenchimento dos códigos IBGE')
    ap.add_argument('--enriquecer-ibge',action='store_true',help='Busca e confere os 92 códigos na API oficial do IBGE; grava uma cópia da planilha')
    args=ap.parse_args()
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    planilha=Path(args.planilha)
    if args.enriquecer_ibge:
        enrich_ibge_codes(planilha)
        return 0
    municipalities=read_municipalities(planilha)
    if args.municipio:
        wanted=normalize_name(args.municipio)
        municipalities=[m for m in municipalities if normalize_name(m['municipio']) == wanted]
        if not municipalities:
            raise SystemExit(f'Município não encontrado na planilha: {args.municipio}')
    missing=[m for m in municipalities if not m['codigo_ibge']]
    LOG.info('Municípios na planilha: %d; códigos IBGE preenchidos: %d; pendentes: %d',len(municipalities),len(municipalities)-len(missing),len(missing))
    if args.validar_cadastro:
        OUT.mkdir(parents=True,exist_ok=True)
        (OUT/'cadastro_pendente.json').write_text(json.dumps(missing,ensure_ascii=False,indent=2),encoding='utf-8')
        return 0
    cfg=read_config(Path(args.config))
    if missing:
        LOG.warning('Municípios sem código IBGE serão registrados como pendentes, sem consulta.')
    selected=municipalities[:args.limite] if args.limite else municipalities
    jobs=[(m,y,r,cfg) for m in selected for y in args.anos for r in cfg['reports']]
    results=[]
    with ThreadPoolExecutor(max_workers=max(1,min(args.workers,5))) as pool:
        futures=[pool.submit(run_one,m,y,r,cfg) for m,y,r,_ in jobs]
        for f in as_completed(futures):
            item=f.result(); results.append(item)
            LOG.info('%s | %s | %s | %s',item['municipio'],item['exercicio'],item['relatorio'],item['status'])
    OUT.mkdir(parents=True,exist_ok=True)
    manifest={'produto':'Painel Fiscal RJ','gerado_em_utc':stamp(),'base_url':BASE,
              'anos_solicitados':args.anos,'municipios_considerados':len(selected),
              'avisos':['Baixa bruta não valida situação vigente/retificada.','Rubricas ISS e cota-parte ICMS não são classificadas automaticamente nesta etapa.'],
              'resultados':sorted(results,key=lambda x:(x['municipio'],x['exercicio'],x['relatorio']))}
    write_json(OUT/'manifesto_coleta.json',manifest)
    with (OUT/'manifesto_coleta.csv').open('w',newline='',encoding='utf-8-sig') as f:
        fields=sorted({k for row in results for k in row if not isinstance(row.get(k), (dict,list))})
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for row in results: w.writerow({k:row.get(k,'') for k in fields})
    counts={}
    for x in results: counts[x['status']]=counts.get(x['status'],0)+1
    LOG.info('Concluído. Resumo: %s',counts)
    return 0 if counts.get('ERRO',0)==0 else 2

if __name__=='__main__': raise SystemExit(main())
