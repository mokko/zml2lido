from pathlib import Path

import pytest
from lxml import etree
from saxonche import PySaxonProcessor

ROOT = Path(__file__).resolve().parents[1]
LIDO = "{http://www.lido-schema.org}"


def group(name, orders, fields):
    items = []
    for i, order in enumerate(orders, 1):
        sort = (
            f'<dataField name="SortLnu"><value>{order}</value></dataField>'
            if order is not None
            else ""
        )
        items.append(
            f"<repeatableGroupItem>{sort}{fields.format(i)}</repeatableGroupItem>"
        )
    return f'<repeatableGroup name="{name}">{"".join(items)}</repeatableGroup>'


@pytest.mark.parametrize(
    "orders, expected",
    [
        (["2", "0", None, "0", "10"], ["2", "4"]),
        (["10", None, "2", ""], ["3", "1"]),
        (["", None], []),
    ],
)
def test_sort_lnu(monkeypatch, orders, expected):
    titles = group(
        "ObjObjectTitleGrp",
        orders,
        '<dataField name="TitleTxt"><value>{0}</value></dataField>',
    )
    labels = group(
        "ObjLabelObjectGrp",
        orders,
        """<dataField name="LabelClb"><value>{0}</value></dataField>
        <dataField name="TransliterationClb"><value>T{0}</value></dataField>
        <dataField name="TranslationClb"><value>U{0}</value></dataField>
        <vocabularyReference name="TypeVoc" instanceName="ObjLabelObjectTypeVgr">
            <vocabularyReferenceItem><formattedValue>Signatur</formattedValue></vocabularyReferenceItem>
        </vocabularyReference>
        <vocabularyReference name="LanguageVoc">
            <vocabularyReferenceItem><formattedValue>de</formattedValue></vocabularyReferenceItem>
        </vocabularyReference>""",
    )
    dimensions = group(
        "ObjDimAllGrp",
        orders,
        """<dataField name="DepthNum"><formattedValue>{0}</formattedValue></dataField>
        <moduleReference name="TypeDimRef">
            <moduleReferenceItem><formattedValue>Tiefe</formattedValue></moduleReferenceItem>
        </moduleReference>""",
    )
    xml = f"""<application xmlns="http://www.zetcom.com/ria/ws/module">
        <modules><module name="Object"><moduleItem id="1">
        <dataField name="ObjTechnicalTermClb"><value>Zeichnung</value></dataField>
        <vocabularyReference name="ObjOrgGroupVoc"><vocabularyReferenceItem>
            <formattedValue>KK-Deutsche Druckgraphik</formattedValue>
        </vocabularyReferenceItem></vocabularyReference>
        {titles}{labels}{dimensions}
        <moduleReference name="ObjOwnerRef"><moduleReferenceItem>
            <formattedValue>Kupferstichkabinett, Staatliche Museen zu Berlin</formattedValue>
        </moduleReferenceItem></moduleReference>
        </moduleItem></module></modules></application>"""

    monkeypatch.chdir(ROOT)  # vocmap.xml
    with PySaxonProcessor(license=False) as proc:
        xslt = proc.new_xslt30_processor().compile_stylesheet(
            stylesheet_file=str(ROOT / "zml2lido/data/xsl/zml2lido.xsl")
        )
        result = xslt.transform_to_string(xdm_node=proc.parse_xml(xml_text=xml))
    doc = etree.fromstring(result.encode())

    def values(path):
        return [element.text for element in doc.findall(".//" + LIDO + path)]

    assert values("titleSet/" + LIDO + "appellationValue") == (
        expected or ["Zeichnung"]
    )
    assert values("measurementValue") == expected
    assert values("inscriptionTranscription") == [
        prefix + i for prefix in ("", "T", "U") for i in expected
    ]
    types = [el.get(LIDO + "type") for el in doc.iter(LIDO + "inscriptions")]
    assert types[: len(expected)] == ["Signatur"] * len(expected)
