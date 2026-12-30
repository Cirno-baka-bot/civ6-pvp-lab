"""核对标签、条件覆盖以及本机实际加载的技能。"""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from production_probe import DB
from test_duel import GAME
from text_probe import _audit, _links, _literals, _references, _sources, _xml

FOLDER=Path(__file__).parent/"runs/local-55a/long"


class TextTests(unittest.TestCase):
    def test_counts_distinct_direct_labels_in_all_column_types(self) -> None:
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute('CREATE TABLE "table" (a LocalizedText, b TEXT, c BLOB)')
            db.executemany('INSERT INTO "table" VALUES (?,?,?)',
                           [("LOC_A","LOC_B",None),("LOC_A","LOC_B_{1}",b"LOC_A")])
            result=_references(db,{"LOC_A":"例","LOC_B":""})
            self.assertEqual((result["total"],result["resolved"]),(3,1))
            self.assertEqual(result["missing"],{"LOC_B":["table.b"],"LOC_B_{1}":["table.b"]})
            with self.assertRaises(ValueError):
                _links(db,[])

    def test_conditional_names_ignore_other_statements_and_reject_unknown_syntax(self) -> None:
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"sample.sql"
            path.write_text("REPLACE INTO TeamPVPGPN(Tag, Text) VALUES ('LOC_A',\n 'a''b');"
                            "SELECT ('LOC_B','other') WHERE 1 AND Text = '号码菌';",encoding="utf8")
            cat: dict[str,str]={}
            self.assertEqual(_literals(cat,path,True),0)
            cat["LOC_GREAT_PERSON_INDIVIDUAL_IMHOTEPI_NAME"]="号码菌"
            self.assertEqual(_literals(cat,path,True),1)
            self.assertEqual(cat["LOC_A"],"a'b")
            self.assertNotIn("LOC_B",cat)
            path.write_text("('LOC_A','zh_Hans_CN',some_function())",encoding="utf8")
            with self.assertRaises(ValueError):
                _literals(cat,path,False)

    def test_xml_overrides_preserve_language_and_delete_by_tag(self) -> None:
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"sample.xml"
            path.write_text('<GameData><LocalizedText><Row Tag="A" Language="en_US"><Text>en</Text></Row>'
                            '<Replace Tag="B" Language="zh_Hans_CN"><Text>新</Text></Replace>'
                            '<Delete Tag="C"/></LocalizedText></GameData>',encoding="utf8")
            cat={"A":"甲","B":"乙","C":"丙"}
            _xml(cat,path)
            self.assertEqual(cat,{"A":"甲","B":"新"})

    @unittest.skipUnless(GAME.is_dir() and DB.exists() and (FOLDER/"Modding.log").is_file(),"local 55")
    def test_actual_early_empire_requirement_and_passive_are_distinct_from_identifiers(self) -> None:
        report=_audit(GAME,FOLDER)
        refs=report["gameplay"]
        self.assertEqual((refs["resolved"],refs["total"]),(13269,13649))
        for table in ("Technologies","Civics","Governors","GovernorPromotions","Boosts"):
            self.assertEqual(refs["tables"][table]["resolved"],refs["tables"][table]["total"])
        self.assertTrue(report["global_report_enabled"])
        details=report["match"]["details"]
        self.assertEqual(details["TRAIT_FREE_BUILDING_WHEN_DISTRICT_MADE"]["checks"]["owner"][0][-1],
                         "CIVIC_EARLY_EMPIRE")
        who="GREAT_PERSON_INDIVIDUAL_ABU_AL_QASIM_AL_ZAHRAWI"
        self.assertEqual(report["match"]["links"][who+".Birth"],["MEDIC_INCREASE_HEAL_RATE"])
        self.assertEqual(details["MEDIC_INCREASE_HEAL_RATE"]["arguments"]["Amount"],"20")
        self.assertEqual(details["GREATPERSON_ABU_AL_QASIM_AL_ZAHRAWI_ACTIVE_HEAL_BONUS"]["arguments"]["Amount"],"5")
        cat,_=_sources(GAME,(FOLDER/"Modding.log").read_text(encoding="utf8"))
        self.assertEqual(cat[who.replace("GREAT_","LOC_GREAT_")+"_NAME"],"左边牙齿疼")
        self.assertEqual(cat["LOC_GREAT_PERSON_INDIVIDUAL_IRENE_OF_ATHENS_NAME"],"art")
