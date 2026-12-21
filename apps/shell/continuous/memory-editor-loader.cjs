// Retain the native rendered preview, raw Markdown, lines, entry anchors,
// graph links and all run controls. Only replace editor state and I/O.
module.exports = function memoryEditor(source) {
  source=source.replaceAll("\r\n","\n");
  function once(anchor,replacement) {
    if (source.split(anchor).length!==2) throw Error("Review native Memory editor placement");
    source=source.replace(anchor,replacement);
  }
  function block(start,end,replacement) {
    const from=source.indexOf(start), to=source.indexOf(end,from);
    if (from<0 || to<=from) throw Error("Review native Memory editor block");
    once(source.slice(from,to),replacement);
  }
  once('"use client";','$&\nimport {useMemoryEditor} from "@camus/continuous/memory-editor.jsx";');
  once('  const [content, setContent] = useState("");','');
  block('  const [editing, setEditing]', '  const [toast, setToast]', '');
  block('  const loadDoc = useCallback(', '  const loadLines = useCallback(',
    '  const {content,revision,editorValue,setEditorValue,editing,saving,ready,notice,start,cancel,loadDoc,saveDoc} =\n'+
    '    useMemoryEditor({layer,docKey,apiFetch,apiUrl,setToast,t});\n\n  const linesRequest=useRef(0);\n');
  once('const loadLines = useCallback(async () => {','$&\n    const request=++linesRequest.current;');
  once('setLines(data?.lines || []);','if (linesRequest.current===request) setLines(data?.lines || []);');
  block('    void loadDoc();','    if (!toast) return;',
    '    setLines([]);\n    if (revision) void loadLines();\n    return ()=>{++linesRequest.current;};\n  }, [revision,loadLines]);\n  useEffect(() => {\n');
  block('  const saveDoc = useCallback(', '  const nicelabel = useMemo(', '');
  once('onClick={() => selectDoc(key)}','disabled={saving || editing} $&');
  once('onClick={() => setEditing(true)}','disabled={!ready} onClick={start}');
  block('onClick={() => {\n                    setEditorValue(content);','className=', 'disabled={saving} onClick={cancel}\n                  ');
  once('disabled={saving}\n                  className="inline-flex','disabled={!ready}\n                  className="inline-flex');
  once('          <div\n            ref={previewRef}', '          {notice}\n          <div\n            ref={previewRef}');
  once('value={editorValue}', 'disabled={saving} $&');
  return source;
};
