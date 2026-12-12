// Keep the native unit for locales with invariant nouns and unknown locales.
const one = {en: "slide", de: "Folie", es: "diapositiva", fr: "diapositive", pt: "slide"};
export function slideUnit(locale, count, fallback) {
  const language = locale.split("-")[0];
  if (language === "ru" || language === "ar") {
    const form = new Intl.PluralRules(locale).select(count);
    if (language === "ru") return ({one: "слайд", few: "слайда"})[form] ?? fallback;
    return ({zero: "شريحة", one: "شريحة", two: "شريحتان", many: "شريحة", other: "شريحة"})[form] ?? fallback;
  }
  return count === 1 ? one[language] ?? fallback : fallback;
}
