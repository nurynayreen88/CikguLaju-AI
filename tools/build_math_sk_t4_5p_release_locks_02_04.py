"""Build exact runtime locks from the three pinned QA-reviewed source banks.
Offline CI only: compares actual SK/SP and reconstructed source digests with
the successful print build. Does not modify the curriculum or deploy."""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BANKS={"02":("d1b7002d4c9708c1093905d985039575cfaaec1c",46368696279),
       "03":("80d648e1e089feac2cd4c63e23666abb0d2e5a00",46369142708),
       "04":("afde972f4449ef672288d4bffc3512ae2f075245",46369870763)}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--qa-root",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    records={}
    for batch,(blob,run) in BANKS.items():
        raw=(ROOT/f"audits/rph_5p_math_sk_t4_batch{batch}_20261130.json").read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==blob
        bank=json.loads(raw)
        assert bank["status"]=="QA_HOLD"
        qa=args.qa_root/batch
        report={r["id"]:r for r in json.loads((qa/"report.json").read_text())}
        assert len(report)==len(bank["records"])
        for item in bank["records"]:
            n=item["lesson_id"][-3:]
            raw=(qa/(n+"_source.json")).read_bytes()
            source=json.loads(raw)
            digest=hashlib.sha256(raw).hexdigest()
            assert source["lesson_id"]==item["lesson_id"] and source["year"]==4
            assert report[item["lesson_id"]]["source_record_sha256"]==digest
            assert item["ready"] is False and n not in records
            records[n]={"batch":batch,"qa_run":run,"source":source,"sha256":digest}
    assert len(records)==34
    args.output.write_text(json.dumps({"status":"QA_HOLD","records":records},ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":
    main()
