# Mervive Code

Mervive Code is a lightweight Windows editor for context engineering with Codex or Claude Desktop. Open a project folder, edit Markdown outlines and TXT transcripts, read PDF references, and keep source code beside them. Your AI app and VS Code can work with the same files on disk.

For example, keep a lesson outline, transcript and PDF worksheet together. Arrange them in reading order, ask your AI app to update the outline, then press **F5** to read the changes. The PDF reader loads nearby pages as you scroll.

**Ctrl-click multiple rows to select them.** Release Ctrl and drag any selected row to move the group. The label beside the pointer shows the item count and the destination folder highlights.

**Drag to move · Ctrl + drop to copy.** Drag a file or folder onto the middle of a destination folder in Mervive, either from its own Explorer or from Windows File Explorer. Drop on the project heading to move an item back to the root. Hold **Ctrl while dropping** to keep the original. Dropping onto a file uses its containing folder. Existing names are skipped.

[Resources · v1 source lines, RAM, CPU and editor benchmarks](RESOURCES.md)

## Try it on Windows

With 64-bit Python 3.12 and Tkinter installed, run these commands in PowerShell:

```powershell
git clone https://github.com/vettive8/mervive-code.git
cd mervive-code
python -m pip install markdown-it-py Pillow Pygments pypdfium2 tkinterdnd2 pywinpty pyte "Send2Trash[nativeLib]"
python viewer.pyw .
```

The final dot opens this repository. Replace it with a quoted path to open another project or an individual file.

## Window title bar

The graphite title bar shows Mervive Code at left and the workspace and active file in the center. Drag the title to move the window, double-click to maximize or restore, and use the pin to keep it above other windows for this session. Right-click the caption for the system menu.

Choose **Alt+M → View → Use Windows title bar** to restore the native caption. This setting is independent of the four header layouts and persists locally. Press F11 in Markdown to hide the whole interface.

## Work with several files

Open a file from Explorer to add a tab. **Ctrl+Tab** cycles through tabs, **Ctrl+W** closes the current one and the dropdown shows full paths. Text tabs keep their own drafts and undo history. Closing the window prompts for unsaved work and restores the last active file on the next launch. Other tabs and the split are session-only.

Choose **Split** or **Ctrl+\\** to pin a read-only snapshot on the left. The right pane can show source, another tab, or a new file. Close the reference with **×** and pin it again to refresh. To launch a lesson beside an example, run `python viewer.pyw --split curriculum.md Notes/README.md` with paths to your files.

Use **Ctrl+N** for a new file in the project root. Right-click a folder or file for sibling and child creation commands. **F2** renames the selected Explorer item. Drag to move and hold Ctrl while dropping to copy.

## Inspect changes with Git

Open **Git → Changes and history** in a repository. Save text edits first. Working entries compare the saved file with the index. Stage selects the file for the next snapshot. Staged entries compare the index with the last commit. Unstage leaves the file on disk. Commit includes all staged files in the repository. Push is a separate confirmation and uses Git's configured remote. The panel shows the command, the last 40 commits and a bounded preview. Use Refresh after changes from another tool.

## Run a Markdown example

Fenced Python blocks labeled `python`, `py` or `python3` have a **Review & run Python** action. Edit the temporary copy and explicitly choose **Run Python** to see output in Run. This does not edit the lesson. Only run trusted examples. Python runs locally with your account's permissions, in the document directory, with isolated imports (`-I`) and a 12 KB input limit. It is not sandboxed. Use **Run → Stop Run** to interrupt it.

Run `python -B check_session.py` and `python -B check_workspace.py` from the repository root on Windows for regression checks. The latter runs a fixed Python fixture and pushes to a disposable local Git remote.

## Read Markdown

Opening or restoring a Markdown file at launch starts fullscreen Flow Mode. Markdown opened inside the IDE stays in the workspace. Press **F11** to toggle Flow Mode or **Esc** to leave it. Move to the top edge for reading controls and the right edge for the scrollbar. **Ctrl+mouse wheel** changes the text size. **Ctrl+F** opens search and **Esc** closes search first.

Markdown opens in Reader. Use **Outline** for a docked heading list or the fullscreen heading menu, **A− / A+** to resize text, and the theme button to cycle through Night, Paper and Sepia. Switch between Reader and Source with **Ctrl+Shift+M**. **Ctrl+F** searches the visible view. Click a checklist box to edit the draft and **Ctrl+S** to save. Reading positions and preferences are stored locally under %LOCALAPPDATA%/Mervive Code.

The reader formats lists, highlights fenced code and pads table columns with monospaced text. It supports heading links, local document links and up to 24 local image previews inside the project. HTML stays literal and remote images stay as descriptions. HTTP and HTTPS links open in your browser when clicked. The editor's 1 MiB preview limit also applies to Reader.

## Open Markdown from Windows Explorer

With Mervive Code.exe built, run the following from the project folder in PowerShell.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\windows\register-markdown.ps1
```

Right-click a .md file and choose **Open with → Mervive Code**. Registration applies to your Windows account and leaves your default editor unchanged. Run the script again if you move the app.

## A typical edit with your AI app

1. Open the same project folder you use in VS Code (or the agent’s worktree) in Mervive. Give Codex or Claude Code access to that folder and ask for a small change.
2. Press **F5** anywhere in Mervive to refresh the folder tree and reload the open file from disk. Expanded folders stay open. If you have unsaved edits, F5 refreshes the tree and keeps your draft. A brief status message confirms the refresh. Launch Mervive without arguments to restore the workspace and document from the last normal window you closed. Close the document tab first to reopen just the folder. A missing file also falls back to the folder. Opening a specific path takes priority. Save checkbox edits with Ctrl+S or choose Save on exit. Session history stores paths, not unsaved drafts.
3. Use **Ctrl+F** to find the relevant code, make your edit, and save with **Ctrl+S**. **Ctrl+Z** undoes an edit. **Ctrl+Y** or **Ctrl+Shift+Z** redoes it.
4. Ask the agent to review the saved change or run the project's tests. If another app writes to the file while you have unsaved edits, Mervive warns you before overwriting it.

Scroll continuously through PDFs in the editor. The scrollbar spans the whole document, and Mervive renders pages near your reading position. TXT opens in the text editor. Opening or restoring a Markdown file at launch starts fullscreen Flow Mode. Markdown opened inside the IDE stays in the workspace. Press **F11** to toggle Flow Mode or **Esc** to leave it. Move to the top edge for reading controls and the right edge for the scrollbar. **Ctrl+mouse wheel** changes the text size. **Ctrl+F** opens search and **Esc** closes search first.

Markdown opens in Reader. Select an MP3, WAV, or MP4 to open it in your default Windows player while you keep editing.

Mervive opens text files up to 1 MiB for editing when their encoding and line endings support a safe round trip. Larger files open as previews. The folder tree expands in place, so you can inspect a nested file and keep the rest of the project in view.

Click an Explorer row and press **Delete** to move the selected file or folder to the Windows Recycle Bin. Right-click a row to open or expand it, copy its path, or delete it.

## Play a code tour

Open a tour from **File → Open Code Tour…** or select its file in Explorer. Mervive Tour Player opens as a separate floating window alongside a dedicated Mervive Code window. **Play** advances automatically. **Previous** and **Next** let you inspect each step at your own pace. **Replay** starts the tour from the first step. Close the player to clear the highlight and keep the code window open. You can also launch the player directly with `pythonw tour_player.pyw`.

To create a tour, save a text file named `walkthrough.codetour.json` in your project. Each step opens a relative path inside the tour folder and highlights the lines containing its exact, unique anchor text. Use a multiline anchor to highlight a block. Tours display captions and source code.

```json
{
  "version": 1,
  "title": "How the app starts",
  "steps": [
    {
      "file": "app.py",
      "anchor": "def main():",
      "text": "The entry point sets up the application.",
      "seconds": 10
    }
  ]
}
```

## Run a project or active file

**Run → Edit Run Configurations** opens or creates `.mervive-run.json` in the project folder. Replace the starter command with the executable and arguments you normally use. Press **F6** to run the first configuration, or pick another under **Run → Run Configuration**. F6 repeats that selection while the project stays open. Mervive saves the active editor file before running.

For example, this project can start an npm development server or build and launch a Windows executable:

```json
{
  "configurations": [
    {
      "name": "Web development server",
      "program": "npm.cmd",
      "args": ["run", "dev"],
      "cwd": "web"
    },
    {
      "name": "Desktop app",
      "program": "build/My App.exe",
      "preLaunchTask": "Build desktop app"
    }
  ],
  "tasks": [
    {
      "name": "Build desktop app",
      "program": "cmake.exe",
      "args": ["--build", "build"]
    }
  ]
}
```

Each argument is a separate string, including arguments with spaces. Commands use installed tools on PATH or an executable path. Relative `cwd` values start at the project folder, and relative executable paths containing a slash start at `cwd`. Optional `env` values override inherited environment variables. You can use `${workspaceFolder}`, `${file}`, `${fileDirname}`, `${python}`, and `${env:NAME}` in command values. To use shell features such as pipelines, choose PowerShell as the program and supply a `-Command` argument.

The **Run** tab shows both the build and application output. A failed build skips launch. Use **Run → Stop Run** to stop the current run. Console apps also accept keyboard input and **Ctrl+C**. GUI executables open their own windows.

**Run → Run Active File** runs an open Python, JavaScript, or PowerShell file from its folder. F6 also uses this action when the project has no configurations. Right-click a supported script, batch file, or Windows executable in the Explorer and choose **Run File** to run it directly.

Choose **Run → Open PowerShell** to open a separate shell in the project folder. Use **View → Toggle Terminal** to hide or show the panel. **Ctrl+Shift+C** copies a selection and **Ctrl+Shift+V** pastes into the active terminal.

## Explorer views

Choose **Order** or **Alphabetical** from the Explorer's **…** menu. In Order, drop at the upper or lower edge of a sibling row to reorder at the blue line. The middle of a folder row accepts a move into that folder in either view. Files and folders can be mixed. Newly discovered entries appear at the end.

The project keeps its view and sequences in `.mervive-order.json`. Each key in `folders` is a relative directory path (`.` for the project root). Its value lists the child names in reading order. An agent can edit this file and you can press **F5** to apply the changes. Switching to Alphabetical preserves your saved order.

## Optional Windows launcher

To show **Mervive Code** in Task Manager, install Visual Studio C++ Build Tools with the x64 toolchain and Windows SDK, then run the following from the repository folder:

```powershell
.\windows\build.ps1
& ".\Mervive Code.exe" .
```

Build the launcher on the computer where you will use it. It loads that computer's Python installation and the adjacent `viewer.pyw`.
