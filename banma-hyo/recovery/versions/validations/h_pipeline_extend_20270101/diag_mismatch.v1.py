AB={'中山直','松本秀','村上章'}
print('abbr->full mismatch', int(((R.jc.isin(AB))!=(R.jockey.isin(LOWJ))).sum()), R[R.jc.isin(AB)].jockey.value_counts().to_dict())
