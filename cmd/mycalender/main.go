package main

import (
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
)

const (
	homeEnv   = "MYCALENDER_HOME"
	pythonEnv = "MYCALENDER_PYTHON"
)

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))
}

func run(args []string, stdout, stderr io.Writer) int {
	root, err := resolveProjectRoot()
	if err != nil {
		fmt.Fprintf(stderr, "mycalender: %v\n", err)
		return 1
	}

	pythonBin, err := resolvePython()
	if err != nil {
		fmt.Fprintf(stderr, "mycalender: %v\n", err)
		return 1
	}

	cmdArgs := append([]string{"-m", "smart_calendar.cli"}, args...)
	cmd := exec.Command(pythonBin, cmdArgs...)
	cmd.Dir = root
	cmd.Env = withPythonPath(os.Environ(), root)
	cmd.Stdin = os.Stdin
	cmd.Stdout = stdout
	cmd.Stderr = stderr

	if err := cmd.Run(); err != nil {
		var exitErr *exec.ExitError
		if errors.As(err, &exitErr) {
			return exitErr.ExitCode()
		}

		fmt.Fprintf(stderr, "mycalender: 启动 Python CLI 失败: %v\n", err)
		return 1
	}

	return 0
}

func resolveProjectRoot() (string, error) {
	if home := os.Getenv(homeEnv); home != "" {
		root, err := filepath.Abs(home)
		if err != nil {
			return "", err
		}
		if isProjectRoot(root) {
			return root, nil
		}
		return "", fmt.Errorf("%s=%s 不是有效的 mycalender 项目根目录", homeEnv, root)
	}

	candidates := make([]string, 0, 2)
	if cwd, err := os.Getwd(); err == nil {
		candidates = append(candidates, cwd)
	}
	if exe, err := os.Executable(); err == nil {
		candidates = append(candidates, filepath.Dir(exe))
	}

	for _, start := range candidates {
		if root, ok := walkUpProjectRoot(start); ok {
			return root, nil
		}
	}

	return "", fmt.Errorf(
		"找不到 smart_calendar/cli.py，请在项目目录内运行，或设置 %s=/path/to/mycalender",
		homeEnv,
	)
}

func resolvePython() (string, error) {
	if configured := os.Getenv(pythonEnv); configured != "" {
		path, err := exec.LookPath(configured)
		if err != nil {
			return "", fmt.Errorf("%s=%s 不可执行", pythonEnv, configured)
		}
		return path, nil
	}

	for _, candidate := range []string{"python3", "python"} {
		if path, err := exec.LookPath(candidate); err == nil {
			return path, nil
		}
	}

	return "", fmt.Errorf("未找到 python3/python，可用 %s 指定解释器", pythonEnv)
}

func walkUpProjectRoot(start string) (string, bool) {
	current, err := filepath.Abs(start)
	if err != nil {
		return "", false
	}

	for {
		if isProjectRoot(current) {
			return current, true
		}
		parent := filepath.Dir(current)
		if parent == current {
			return "", false
		}
		current = parent
	}
}

func isProjectRoot(dir string) bool {
	info, err := os.Stat(filepath.Join(dir, "smart_calendar", "cli.py"))
	return err == nil && !info.IsDir()
}

func withPythonPath(env []string, root string) []string {
	absRoot, err := filepath.Abs(root)
	if err != nil {
		absRoot = root
	}

	result := make([]string, 0, len(env)+1)
	found := false
	for _, item := range env {
		if len(item) >= 11 && item[:11] == "PYTHONPATH=" {
			found = true
			current := item[11:]
			if current == "" {
				result = append(result, "PYTHONPATH="+absRoot)
			} else {
				result = append(result, "PYTHONPATH="+absRoot+string(os.PathListSeparator)+current)
			}
			continue
		}
		result = append(result, item)
	}

	if !found {
		result = append(result, "PYTHONPATH="+absRoot)
	}

	return result
}
