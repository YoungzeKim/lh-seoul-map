"""LH 공고 페이지의 주택군별 공급호수·모집인원·신청건수(실시간 인터넷 청약 현황)를 읽어 data/lh_status.json에 저장한다.

실행: python -X utf8 -I AI전용/scripts/fetch_lh_status.py   (그다음 build_map.py로 지도에 반영)
공개 사이트(GitHub Pages)는 이 파일의 사본을 GitHub Actions가 15분마다 --out status.json으로 실행한다(AI 없음).
신청건수는 주택군 단위이며, 기숙사형은 한 주택군의 남성·여성 모집을 합친 숫자다.
"""
import html as H, json, re, subprocess, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

AI = Path(__file__).resolve().parents[1]
OUT = AI / 'data' / 'lh_status.json'
ANNS = {'LH26Q4_YOUTH': '2015122300021160', 'LH26Q4_DORM': '2015122300021163'}
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
URL = 'https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancInfo.do?panId={}&ccrCnntSysDsCd=03&uppAisTpCd=13&aisTpCd=26&mi=1026'
num = lambda s: int(s.replace(',', '')) if s and s.replace(',', '').isdigit() else None


def parse(page):
    t = re.search(r'<table id="htyListTb09".*?</table>', page, re.S)  # 주택군·성별용도·공급·모집·신청이 모두 있는 표
    if not t:
        raise SystemExit('LH 현황 표(htyListTb09)를 찾지 못함: 페이지 구조가 바뀌었을 수 있음')
    groups = {}
    for r in re.findall(r'<tr>(.*?)</tr>', t.group(0), re.S):
        if 'goSbsc' not in r:
            continue
        td = [re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', '', c))).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)]
        nums = [num(c) for c in td]
        k = max(i for i, v in enumerate(nums) if v is not None)  # 신청건수 열
        supply, recruit, apply_ = nums[k - 2], nums[k - 1], nums[k]
        house = td[1]
        sex = {'남성전용': 'M', '여성전용': 'F'}.get(td[4], 'A')
        g = groups.setdefault(house, {'supply': 0, 'recruit': 0, 'apply': apply_, 'by_sex': {}})
        g['supply'] += supply or 0
        g['recruit'] += recruit or 0
        if g['apply'] != apply_:
            raise SystemExit(f'{house}: 같은 주택군인데 신청건수가 다름 {g["apply"]} / {apply_}')
        s = g['by_sex'].setdefault(sex, {'supply': 0, 'recruit': 0})
        s['supply'] += supply or 0
        s['recruit'] += recruit or 0
    return groups


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=OUT)
    dest = ap.parse_args().out
    kst = datetime.now(timezone(timedelta(hours=9)))  # GitHub Actions(UTC)에서도 한국 시각으로 적는다
    out = {'fetched_at': kst.strftime('%Y-%m-%dT%H:%M'), 'note': '신청건수: LH 공고 페이지의 현재 인터넷 청약신청자 현황(주택군 단위)', 'anns': {}}
    for aid, pan in ANNS.items():
        # LH는 해외 서버(GitHub Actions) 접속에 가끔 답을 안 한다. 4번까지 다시 시도하고, 그래도 안 되면 기존 파일을 그대로 둔다.
        for attempt in range(4):
            page = subprocess.run(['curl', '-s', '-m', '45', '--connect-timeout', '20', '-A', UA, '-H', 'Accept-Language: ko-KR,ko;q=0.9',
                                   URL.format(pan)], capture_output=True).stdout.decode('utf-8', 'replace')
            if len(page) >= 50000:
                break
            print(f'{aid}: 응답 {len(page)}자, {attempt + 1}번째 실패', flush=True)
            time.sleep(15)
        else:
            raise SystemExit(f'{aid}: LH 페이지 응답이 너무 짧음({len(page)}자) - 접속이 막혔을 수 있음')
        g = parse(page)
        out['anns'][aid] = {'url': URL.format(pan), 'groups': g,
                            'total': {k: sum(v[k] for v in g.values()) for k in ('supply', 'recruit', 'apply')}}
        print(aid, len(g), out['anns'][aid]['total'])
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
