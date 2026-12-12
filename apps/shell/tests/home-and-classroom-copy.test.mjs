import test from "node:test";
import assert from "node:assert/strict";
import { homeGreeting } from "../lib/home-greeting.mjs";
import { slideUnit } from "../lib/slide-unit.mjs";

test("Home follows the local Chat day parts and has a neutral initial render", () => {
  assert.equal(homeGreeting(null), "Welcome");
  for (const [hours, expected] of [
    [[0, 4, 22, 23], "Welcome back"], [[5, 11], "Good morning"],
    [[12, 16], "Good afternoon"], [[17, 21], "Good evening"],
  ]) {
    for (const h of hours) assert.equal(homeGreeting(new Date(2026, 9, 1, h, 0).getTime()), expected);
  }
});

test("Classroom keeps localized slide units, including singular and invariant forms", () => {
  for (const [locale, word] of Object.entries({
    "en-US":"slide", "pt-BR":"slide", "de-DE":"Folie", "es-MX":"diapositiva", "fr-FR":"diapositive",
  })) {
    assert.equal(slideUnit(locale, 1, "plural"), word);
    assert.equal(slideUnit(locale, 2, "plural"), "plural");
  }
  for(const locale of ["ja-JP", "ko-KR", "zh-CN", "zh-TW", "vi-VN", "it-IT"])
    assert.equal(slideUnit(locale, 1, "native"), "native");
  assert.equal(slideUnit("ru-RU", 21, "plural"), "слайд");
  assert.equal(slideUnit("ru-RU", 2, "plural"), "слайда");
  assert.equal(slideUnit("ru-RU", 11, "plural"), "plural");
  assert.equal(slideUnit("ar-SA", 2, "plural"), "شريحتان");
});
