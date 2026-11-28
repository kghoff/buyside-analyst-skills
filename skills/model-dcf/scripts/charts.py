"""The '% of EV covered by discounted FCF' column chart (the course's Market DCF chart), in the house style of the
Idio Chart tab used by model-industry/scripts/charts.py (14 pt bold title, grey 404040 axis text, light E0E0E0
gridlines, thin D9D9D9 border). One series: the DCF tab's Cumulative PV % of EV row, years 1-30, with a % label on
each bar. The title and the year labels are cell links (text), so the title's P/E moves with the user's inputs.
anchor() is model-industry's two-cell anchor, unchanged."""
import math

from xlsx import esc

BAR = "3F78D1"
NS = ('xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')


def _txt(sz, b=0):
    return (f'<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="{sz}" b="{b}"><a:solidFill>'
            '<a:srgbClr val="404040"/></a:solidFill></a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>')


def _str_cache(vals):
    pts = "".join(f'<c:pt idx="{j}"><c:v>{esc(str(v))}</c:v></c:pt>' for j, v in enumerate(vals))
    return f'<c:strCache><c:ptCount val="{len(vals)}"/>{pts}</c:strCache>'


def _num_cache(vals, fmt):
    pts = "".join(f'<c:pt idx="{j}"><c:v>{float(v)!r}</c:v></c:pt>' for j, v in enumerate(vals)
                  if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v))
    return f'<c:numCache><c:formatCode>{esc(fmt)}</c:formatCode><c:ptCount val="{len(vals)}"/>{pts}</c:numCache>'


def ev_share_chart(title_ref, title_text, cat_ref, cat_vals, val_ref, vals):
    """title_ref: the cell holding the title (title_text = its cached text); cat: year labels; val: the share row."""
    title = (f'<c:title><c:tx><c:strRef><c:f>{esc(title_ref)}</c:f>{_str_cache([title_text])}</c:strRef></c:tx>'
             f'<c:overlay val="0"/>{_txt(1400, 1)}</c:title>')
    lbl = ('<c:dLbls><c:numFmt formatCode="0%" sourceLinked="0"/><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>'
           f'{_txt(700)}<c:dLblPos val="outEnd"/><c:showLegendKey val="0"/><c:showVal val="1"/><c:showCatName val="0"/>'
           '<c:showSerName val="0"/><c:showPercent val="0"/><c:showBubbleSize val="0"/></c:dLbls>')
    ser = (f'<c:ser><c:idx val="0"/><c:order val="0"/><c:tx><c:v>Cumulative PV % of EV</c:v></c:tx>'
           f'<c:spPr><a:solidFill><a:srgbClr val="{BAR}"/></a:solidFill></c:spPr><c:invertIfNegative val="0"/>{lbl}'
           f'<c:cat><c:strRef><c:f>{esc(cat_ref)}</c:f>{_str_cache(cat_vals)}</c:strRef></c:cat>'
           f'<c:val><c:numRef><c:f>{esc(val_ref)}</c:f>{_num_cache(vals, "0%")}</c:numRef></c:val></c:ser>')
    bar = (f'<c:barChart><c:barDir val="col"/><c:grouping val="clustered"/><c:varyColors val="0"/>{ser}'
           '<c:gapWidth val="60"/><c:axId val="301"/><c:axId val="302"/></c:barChart>')
    cat_ax = ('<c:catAx><c:axId val="301"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="0"/>'
              '<c:axPos val="b"/><c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/>'
              '<c:minorTickMark val="none"/><c:tickLblPos val="low"/><c:spPr><a:ln w="9525"><a:solidFill>'
              f'<a:srgbClr val="BFBFBF"/></a:solidFill></a:ln></c:spPr>{_txt(900)}<c:crossAx val="302"/>'
              '<c:crosses val="autoZero"/><c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/>'
              '<c:noMultiLvlLbl val="0"/></c:catAx>')
    val_ax = ('<c:valAx><c:axId val="302"/><c:scaling><c:orientation val="minMax"/><c:max val="1"/><c:min val="0"/>'
              '</c:scaling><c:delete val="0"/><c:axPos val="l"/><c:majorGridlines><c:spPr><a:ln w="6350"><a:solidFill>'
              '<a:srgbClr val="E0E0E0"/></a:solidFill></a:ln></c:spPr></c:majorGridlines>'
              '<c:numFmt formatCode="0%" sourceLinked="0"/><c:majorTickMark val="none"/><c:minorTickMark val="none"/>'
              f'<c:tickLblPos val="nextTo"/><c:spPr><a:ln><a:noFill/></a:ln></c:spPr>{_txt(900)}<c:crossAx val="301"/>'
              '<c:crosses val="autoZero"/><c:crossBetween val="between"/><c:majorUnit val="0.2"/></c:valAx>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<c:chartSpace {NS}><c:date1904 val="0"/><c:lang val="en-US"/><c:roundedCorners val="0"/>'
            f'<c:style val="2"/><c:chart>{title}<c:autoTitleDeleted val="0"/><c:plotArea><c:layout/>{bar}{cat_ax}'
            f'{val_ax}<c:spPr><a:noFill/></c:spPr></c:plotArea><c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/>'
            '</c:chart><c:spPr><a:solidFill><a:schemeClr val="bg1"/></a:solidFill><a:ln w="9525"><a:solidFill>'
            '<a:srgbClr val="D9D9D9"/></a:solidFill></a:ln></c:spPr><c:printSettings><c:headerFooter/>'
            '<c:pageMargins b="0.75" l="0.7" r="0.7" t="0.75" header="0.3" footer="0.3"/><c:pageSetup/>'
            '</c:printSettings></c:chartSpace>')


def anchor(col, row, nid, name, rid, ncols=9, nrows=20):
    # two-cell anchor: the chart covers exactly ncols x nrows cells, whatever row height the app draws empty rows at
    # (LibreOffice draws them ~14 pt, so a fixed 320 pt chart ran into the note under it)
    return (f'<xdr:twoCellAnchor editAs="oneCell"><xdr:from><xdr:col>{col}</xdr:col><xdr:colOff>0</xdr:colOff>'
            f'<xdr:row>{row}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:to><xdr:col>{col + ncols}</xdr:col>'
            f'<xdr:colOff>0</xdr:colOff><xdr:row>{row + nrows}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to>'
            '<xdr:graphicFrame macro="">'
            f'<xdr:nvGraphicFramePr><xdr:cNvPr id="{nid}" name="{name}"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr>'
            '<xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm><a:graphic>'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
            '<c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
            f'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="{rid}"/>'
            "</a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor>")
