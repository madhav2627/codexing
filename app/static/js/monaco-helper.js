(function () {
  var monacoPromise = null;

  function loadMonaco() {
    if (monacoPromise) return monacoPromise;
    monacoPromise = new Promise(function (resolve, reject) {
      if (window.monaco && window.monaco.editor) {
        return resolve(window.monaco);
      }
      var loaderScript = document.createElement('script');
      loaderScript.src = '/static/vendor/monaco/vs/loader.js';
      loaderScript.onload = function () {
        window.require.config({ paths: { vs: '/static/vendor/monaco/vs' } });
        window.require(['vs/editor/editor.main'], function () {
          resolve(window.monaco);
        }, reject);
      };
      loaderScript.onerror = reject;
      document.head.appendChild(loaderScript);
    });
    return monacoPromise;
  }

  function currentMonacoTheme() {
    return document.documentElement.classList.contains('dark') ? 'vs-dark' : 'vs';
  }

  async function createEditor(containerEl, opts) {
    opts = opts || {};
    var monaco = await loadMonaco();
    var editor = monaco.editor.create(containerEl, {
      value: opts.value || '',
      language: opts.language || 'python',
      theme: currentMonacoTheme(),
      automaticLayout: true,
      minimap: { enabled: false },
      fontSize: opts.fontSize || 14,
      fontFamily: "'JetBrains Mono', 'Fira Code', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
      lineNumbers: 'on',
      tabSize: 4,
      insertSpaces: true,
      scrollBeyondLastLine: false,
      roundedSelection: true,
      padding: { top: 12, bottom: 12 },
      readOnly: Boolean(opts.readOnly),
    });

    window.addEventListener('cc:theme-changed', function () {
      monaco.editor.setTheme(currentMonacoTheme());
    });

    return { monaco: monaco, editor: editor };
  }

  window.CCMonaco = {
    load: loadMonaco,
    create: createEditor,
    theme: currentMonacoTheme,
  };
})();
