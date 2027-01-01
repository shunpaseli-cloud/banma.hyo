import pathlib
p=pathlib.Path('ops/prod/graded_p4_apply.py'); s=p.read_text()
s=s.replace("for k in ('rid', 'race_id', 'raceid', 'race_key'):", "for k in ('rid', 'race_id', 'raceid', 'race_key', 'レースid', 'レース'):")
s=s.replace("for k in ('race_no', 'raceno', 'race', 'r'):", "for k in ('race_no', 'raceno', 'race', 'r', 'レース番号', 'レースno', 'r番号'):")
s=s.replace("for k in ('box', 'box_p4_layer_rule', 'p4_box', 'box_p4', 'trifecta_box', 'top3', 'box3'):", "for k in ('box', 'box_p4_layer_rule', 'p4_box', 'box_p4', 'trifecta_box', 'top3', 'box3', '3頭box', '買い目'):")
s=s.replace("for k in ('layer', '層', 'race_layer'):", "for k in ('layer', '層', 'race_layer', 'レイヤー'):")
s=s.replace("for pre in ('umaban', 'uma', 'horse_no', 'box', 'u', 'n'):", "for pre in ('umaban', 'uma', 'horse_no', 'box', 'u', 'n', '馬番', '馬'):")
p.write_text(s)
