export const fields = {
  approach: ["Start with", {example:"An example", principle:"A principle", question:"A question"}],
  pace: ["Pace", {step:"One step at a time", concise:"A concise overview"}],
  support: ["Help", {hint:"A hint first", worked:"A worked example"}],
  challenge: ["Emphasis", {foundation:"Build foundations", transfer:"Apply in a new case"}],
};
export const chinese = {
  approach:"开始方式", example:"例子", principle:"原理", question:"问题",
  pace:"节奏", step:"分步学习", concise:"简明概述", challenge:"侧重",
  foundation:"打好基础", transfer:"迁移应用", support:"帮助", hint:"先看提示", worked:"完整示例",
};
export function labelChoices(values,zh) {
  return options.map(([key,[,list]])=>zh ? chinese[values[key]] : list[values[key]]).filter(Boolean).join(" · ");
}
export const options = Object.entries(fields);
export const channelName = "camus-teaching-change";
