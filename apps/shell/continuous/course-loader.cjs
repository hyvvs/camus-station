const {createHash}=require("node:crypto");
module.exports=function courseLoader(input) {
  const source=input.replace(/\r\n/g,"\n");
  const anchor="const response = await fetch('/api/chat/pi', {";
  if (createHash("sha256").update(source).digest("hex")!=="f8644426d3b558353d16bf9171703d3ee706d382c40193942bcdd14f043a80eb" ||
      source.split(anchor).length!==2) throw Error("Review native discussion dispatch");
  return source.replace(anchor,
    "const response = await (courseDiscussion(requestTemplate, controller.signal) ?? fetch('/api/chat/pi', {")
    .replace("signal: controller.signal,\n  });\n\n  if (!response.ok)",
      "signal: controller.signal,\n  }));\n\n  if (!response.ok)")+
    '\nimport {courseDiscussion} from "@camus/continuous/course-discussion.mjs";\n';
};
