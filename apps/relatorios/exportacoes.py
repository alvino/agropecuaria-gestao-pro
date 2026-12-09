"""Renderizadores de relatórios; não consultam nem modificam o banco."""
import csv
from io import BytesIO, StringIO
from datetime import date, datetime
from decimal import Decimal
from xml.sax.saxutils import escape
import re

CONTROLES_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")

LIMITE=10000

def texto(v):
    if v is None: return ''
    if isinstance(v,(date,datetime)): return v.isoformat()
    return CONTROLES_XML.sub("�",str(v))

def seguro(v):
    if isinstance(v,str) and (v.lstrip()[:1] in ('=','+','-','@') or v[:1] in ('\t','\r','\n')): return "'"+v
    return texto(v)

def blocos(titulo, metadados, d):
    yield 'Identificação', ['Campo','Valor'], [('Relatório',titulo),*metadados]
    yield 'Indicadores',['Indicador','Valor'],d.get('indicadores',[])
    if 'secoes' in d:
        for s in d['secoes']: yield s['titulo'],s['colunas'],s['linhas']
    else:
        yield 'Detalhamento',d['colunas'],d['linhas']
        if d.get('grupos'): yield 'Grupos',['Grupo','Total'],d['grupos']
        if 'movimentos' in d: yield 'Movimentações',['Propriedade','Lote','Animal','Evento','Data'],d['movimentos']

def csv_bytes(bs):
    out=StringIO(newline=''); w=csv.writer(out,delimiter=';')
    for t,cs,ls in bs:
        w.writerow([seguro(t)]); w.writerow([seguro(c) for c in cs]); w.writerows([seguro(v) for v in linha] for linha in ls); w.writerow([])
    return out.getvalue().encode('utf-8-sig')

def xlsx_bytes(bs):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb=Workbook(); wb.remove(wb.active)
    for i,(t,cs,ls) in enumerate(bs,1):
        ws=wb.create_sheet(f'{i:02d} Dados'); ws.append([texto(t)]); ws.append([texto(c) for c in cs]); ws.freeze_panes='A3'
        for c in ws[2]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='24563C')
        for linha in ls:
            ws.append([v if isinstance(v,(int,float,date,datetime,Decimal)) and not isinstance(v,bool) else texto(v) for v in linha])
            for c in ws[ws.max_row]:
                if isinstance(c.value,str): c.data_type='s'
        ws['A1'].data_type='s'; ws['A1'].font=Font(bold=True)
        for c in ws[2]: c.data_type='s'
        ws.auto_filter.ref=f'A2:{get_column_letter(len(cs))}{ws.max_row}'
        for j in range(1,len(cs)+1): ws.column_dimensions[get_column_letter(j)].width=min(48,max(16,len(str(cs[j-1]))+3))
    out=BytesIO(); wb.save(out); return out.getvalue()

def pdf_bytes(bs):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    out=BytesIO(); doc=SimpleDocTemplate(out,pagesize=landscape(A4),leftMargin=28,rightMargin=28,topMargin=32,bottomMargin=32)
    styles=getSampleStyleSheet(); cell=ParagraphStyle('Celula',fontName='Helvetica',fontSize=7,leading=9,splitLongWords=True)
    def p(v): return Paragraph(escape(texto(v)).replace('\n','<br/>'),cell)
    story=[Paragraph('AgroPecuária Gestão Pro',styles['Title'])]
    for t,cs,ls in bs:
        story.extend([Paragraph(escape(t),styles['Heading2'])])
        # LongTable divide páginas e repete cabeçalhos. Linhas muito altas podem exceder uma página.
        rows=[[p(c) for c in cs]]+[[p(v) for v in linha] for linha in ls]
        table=LongTable(rows,colWidths=[(doc.width-6)/len(cs)]*len(cs),repeatRows=1,splitByRow=1,splitInRow=1)
        table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#DCE9DF')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.25,colors.lightgrey),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F5F7F5')])]))
        story.extend([table,Spacer(1,12)])
    def rodape(c,d): c.setFont('Helvetica',8); c.drawRightString(d.pagesize[0]-28,18,f'Página {d.page}')
    doc.build(story,onFirstPage=rodape,onLaterPages=rodape); return out.getvalue()
