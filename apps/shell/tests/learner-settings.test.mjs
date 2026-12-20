import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import learnerSettings from "../continuous/learner-settings-loader.cjs";
import {settingsGroups} from "../lib/settings.mjs";

test("the native activity surface retains every original section and one learner editor",()=>{
  const path = new URL("../../../upstream/deeptutor/web/app/(utility)/settings/progress/page.tsx",import.meta.url);
  const original = readFileSync(path,"utf8");
  const integrated = learnerSettings(original);
  assert.equal(integrated.split("<LearnerSettings />").length,2);
  assert.equal(integrated.replace('\nimport {LearnerSettings} from "@camus/components/learner-settings.jsx";',"")
    .replace("\n      <LearnerSettings />",""),original);
  assert.throws(()=>learnerSettings(original.replace('t("Learning progress")','t("Other")')));
  assert.throws(()=>learnerSettings(original+original));
});

test("profile searches return the existing learning progress destination",()=>{
  for (const query of ["learner profile","personalization","teaching preferences"]) {
    const groups=settingsGroups({query});
    assert(JSON.stringify(groups).includes("/settings/progress"),query);
  }
});
