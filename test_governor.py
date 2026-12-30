"""核实晋升收益和留出测试集。"""
import hashlib
from pathlib import Path
import re
import unittest
import zipfile
from xml.etree import ElementTree as ET

from governor_fit import advantages,eta,examples
from client.train_governor import literal,rates
from test_volley_guest import _run_extra


def governor_probe(archive: Path,nodes: list[str],edges: list[str],game: Path | None=None) -> str:
    sources: list[str]=[]
    if game:
        folder=game/"DLC/Expansion2/UI/Additions"
        for file,digest,callback in [
            ("GovernorPanel","e11248b336997ccbd72c961a598e070b860d28e5de7b71124ada055a82ff2d0d","OnAppointGovernor"),
            ("GovernorAssignmentChooser","c1b53483b41a48bac970f2e8e538a910512c538fddcddaf65511a4a618e2aa89","ConfirmedAssignment"),
            ("GovernorDetailsPanel","18c41465294313a6185a61e0749a72cb2b53ccfa314b5d668211bb74cb354f57","ApplyPromotion")]:
            data=(folder/(file+".lua")).read_bytes()
            if hashlib.sha256(data).hexdigest()!=digest:
                raise ValueError("governor UI changed")
            text=data.decode("utf-8-sig").replace("\r\n","\n")
            block,=re.findall(r"^function "+callback+r"\(.*?^end[ \t]*$",text,re.M|re.S)
            sources.append(re.sub(r":(?:number|table)\b","",block))
    with zipfile.ZipFile(archive) as z:
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "governor","test_campaign.lua","\n".join(sources))


class GovernorTests(unittest.TestCase):
    def test_should_detect_conflicting_or_changed_sql_and_modifier_types(self) -> None:
        doc=ET.Element("GameInfo")
        sets=ET.SubElement(doc,"GovernorPromotionSets")
        links=ET.SubElement(doc,"GovernorPromotionModifiers")
        types=ET.SubElement(doc,"Modifiers")
        args=ET.SubElement(doc,"ModifierArguments")
        sql: list[str]=[]
        for role,yield_type,amount in [("RESEARCHER","SCIENCE","0.8"),("CONNOISSEUR","CULTURE","0.6")]:
            name="GOVERNOR_PROMOTION_EDUCATOR_"+role
            mod=role+"_"+yield_type+"_CITIZEN"
            ET.SubElement(sets,"Row",GovernorType="GOVERNOR_THE_EDUCATOR",GovernorPromotion=name)
            for parent,values in [(links,{"GovernorPromotionType":name}),
                                  (types,{"ModifierType":"MODIFIER_SINGLE_CITY_ADJUST_CITY_YIELD_PER_POPULATION"}),
                                  (args,{"Name":"YieldType","Value":"YIELD_"+yield_type}),
                                  (args,{"Name":"Amount","Value":"1"})]:
                row=ET.SubElement(parent,"Row")
                ET.SubElement(row,"ModifierId").text=mod
                for key,value in values.items():
                    ET.SubElement(row,key).text=value
            sql.append(f"UPDATE ModifierArguments SET Value='{amount}' WHERE ModifierId='{mod}' AND Name='Amount';")
        self.assertEqual(rates(doc,"\n".join(sql)),[8,6])
        with self.assertRaises(ValueError):
            rates(doc,"\n".join(sql*2))
        types.clear()
        with self.assertRaises(ValueError):
            rates(doc,"\n".join(sql))

    def test_should_never_apply_delayed_benefits_retroactively(self) -> None:
        for rem in range(1,301):
            for delay in (0,1,2,8,100):
                left,steps=rem,0
                while left>0:
                    left-=13+(8 if steps>=delay else 0)
                    steps+=1
                self.assertEqual(eta(rem,13,8,delay),steps)
        with self.assertRaises(ValueError):
            eta(1,0)

    def test_should_value_slower_unlock_and_respect_symmetry(self) -> None:
        a=advantages((5,50,600,50,30),[8,6])
        b=advantages((5,50,30,50,600),[6,8])
        self.assertGreater(sum(a),0)
        self.assertEqual(list(a),[-value for value in b])
        self.assertEqual(sum(advantages((5,50,30,50,30),[8,6])),0)

    def test_should_require_rates_and_valid_weights(self) -> None:
        with self.assertRaises(ValueError):
            rates(ET.Element("GameInfo"),"")
        for w in ([1,2,3],[1,2,3,5],[True,3,3,3],[-1,3,3,5]):
            with self.assertRaises(ValueError):
                literal(w)
        pool=[[20,40],[55,80]]
        self.assertEqual(examples(91,40,pool,[8,6]),examples(91,40,pool,[8,6]))
