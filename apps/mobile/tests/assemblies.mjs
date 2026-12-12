import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {ballots,searchSeats,toggle,shareCard} from "../src/lib/elections.ts";

const districts=JSON.parse(readFileSync(process.argv[2],"utf8"));
const seats=districts.flatMap(d=>d.items);
assert.equal(districts.length,75);
assert.equal(new Set(seats.map(s=>s.code)).size,403);
let count=0;
for(const district of districts) {
  const local=searchSeats(seats,district.district,"");
  assert.equal(local.length,district.items.length);
  for(const seat of local) {
    for(const query of [seat.name,seat.name_hi,seat.code])
      assert.ok(query && searchSeats(seats,"",query).includes(seat));
    const groups=ballots(district.candidates,seat.code);
    assert.equal(groups.length,1);
    const rows=groups[0];
    assert.ok(rows.length>=3 && rows.every(r=>r.kind==="ASSEMBLY_RESULT" && r.year===2022 &&
      r.assembly_code===seat.code && Number.isInteger(r.votes) && r.votes>=0));
    count+=rows.length;
    for(const hi of [true,false]){
      assert.ok(shareCard(seat,hi).includes(seat.source.url));
      assert.ok(shareCard(seat,hi,"https://example.org").endsWith("/elections/"+district.district+"/seat/"+seat.code));
    }
  }
}
assert.equal(count,4442);
assert.equal(searchSeats(seats,"","४०३")[0].code,"403");
assert.deepEqual(["a","b","c","d","b"].reduce(toggle,[]),["a","c"]);
const sample=districts[0].candidates.find(c=>c.kind==="ASSEMBLY_RESULT");
assert.equal(ballots([sample,{...sample,year:2017},{...sample,register_id:"different"}],sample.assembly_code).length,3);
console.log("75 districts, 403 seats, 4442 rows, bilingual search, sharing and comparison passed");
