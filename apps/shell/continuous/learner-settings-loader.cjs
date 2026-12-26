// Keep the native activity and progress components, including their error states.
module.exports = function learnerSettings(source) {
  const title = '<Header title={t("Learning progress")} description={t("Review your own reading and learning activity.")} />';
  if (!source.startsWith('"use client";') || source.split(title).length !== 2)
    throw Error("Review native learner profile placement");
  return source.replace('"use client";', '$&\nimport {LearnerSettings} from "@camus/components/learner-settings.jsx";')
    .replace(title, title + '\n      <LearnerSettings />');
};
