import os
import subprocess
import sublime
import sublime_plugin

def load_settings():
    s = sublime.load_settings("rg_fzf_search.sublime-settings")
    return {
        "rg": s.get("rg_path", "rg"),
        "fzf": s.get("fzf_path", "fzf"),
        "default_args": s.get("default_args", ["--no-ignore", "-S"]),  # -S=smart case
        "cwd_strategy": s.get("cwd_strategy", "first_folder")  # first_folder | active_file | window_cwd
    }

def project_root(window, strategy):
    try:
        if strategy == "active_file":
            v = window.active_view()
            if v and v.file_name():
                return os.path.dirname(v.file_name())
        if strategy == "window_cwd":
            return window.folders()[0] if window.folders() else os.getcwd()
        # default: first_folder
        return window.folders()[0] if window.folders() else os.getcwd()
    except Exception:
        return os.getcwd()

class RgFzfSearchCommand(sublime_plugin.WindowCommand):
    def run(self):
        self.window.show_input_panel("RG+FZF query:", "", self.on_done, None, None)

    def on_done(self, query):
        st = load_settings()
        root = project_root(self.window, st["cwd_strategy"])

        # rg 输出 vimgrep 格式：file:line:col:match
        rg_cmd = [st["rg"], "--vimgrep"] + st["default_args"] + [query, "."]
        try:
            rg_proc = subprocess.Popen(
                rg_cmd,
                cwd=root,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL
            )
        except Exception as e:
            sublime.error_message("Failed to start ripgrep: {}".format(e))
            return

        try:
            fzf_cmd = [st["fzf"], "--ansi", "--no-sort", "--nth=4..", "--delimiter=:", "--with-nth=4.."]

            # fzf_cmd = [st["fzf"], "--ansi", "--no-sort", "--nth=4..", "--delimiter=:",
            # "--with-nth=4..",
            # "--preview", "bat --style=numbers --color=always --line-range :500 {1} --highlight-line {2}",
            # "--preview-window", "up,60%,border"
            # ]

            fzf_proc = subprocess.Popen(
                fzf_cmd,
                stdin=rg_proc.stdout,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL
            )
            rg_proc.stdout.close()
            out, _ = fzf_proc.communicate()
        except Exception as e:
            sublime.error_message("Failed to start fzf: {}".format(e))
            return

        if not out:
            return

        try:
            line = out.decode("utf-8", errors="ignore").strip()
            # 期望形如：path:line:col:the matched text...
            parts = line.split(":", 3)
            if len(parts) < 3:
                return
            path = os.path.normpath(os.path.join(root, parts[0]))
            lineno = int(parts[1]) if parts[1].isdigit() else 1
            colno = int(parts[2]) if parts[2].isdigit() else 1

            target = "{}:{}:{}".format(path, lineno, colno)
            self.window.open_file(target, sublime.ENCODED_POSITION)
        except Exception as e:
            sublime.error_message("Parse output failed: {}\nLine: {}".format(e, line))
