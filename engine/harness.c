/* The test program of Printerator: the cases of cases.c, each in its own process.
**
**   harness [options] run FROM TO    the cases FROM to TO - 1, one after the other
**
** A case calls ft_printf (what it writes on fd 1 is captured, not printed),
** then snprintf with the same arguments: what printf prints. A crash, a
** timeout or a leak ends only its own process. A process ft_printf forks is
** killed after the timeout and 1 s of CPU time, or the smaller limit of the
** user (ulimit -t).
**
** Options: --fail-malloc K (the malloc number K returns NULL), --fail-write K
** (the write number K returns -1; 0: every write does), --timeout S (whole
** seconds, 1 or more: alarm(0) would be no timeout at all),
** --max-timeouts N (after N timeouts in a row, the other cases are not run:
** an ft_printf that loops would take hours), --lang fr.
**
** It prints one event a line on its standard output:
**   G <i> <ret> <len>      what ft_printf returned, then the bytes it wrote and a newline
**   E <i> <ret> <len>      what printf returns, then the bytes it prints and a newline
**   S <i> mallocs=<n> writes=<n>
**   M <i> <kind> <msg>     memory: L a leak, O out of bounds, M a memory error, C a crash, X internal
**   K <i> <signal>         the case crashed
**   T <i>                  the case took more than the timeout
**   A <i>                  not run: too many cases in a row took more than the timeout
** Memory: each block is next to a protected page and becomes unreachable when
** freed (alloc.c and guard.c, from libfterator); what is still allocated at
** the end of a case is a leak. */
#include <errno.h>
#include <limits.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#include "printerator.h"
#include "lft_internal.h"

#define CAPTURE (1 << 20)

int				lft_en = 1;
char			g_expected[CAPTURE];
size_t			g_expected_size = CAPTURE;

ssize_t			__real_write(int fd, const void *buf, size_t n);

static char		g_got[CAPTURE];
static size_t	g_got_len;
static long		g_writes;
static long		g_write_fail_at;
static int		g_write_fail_all;
static int		g_case;
static long		g_mallocs_before;
static char		g_out[CAPTURE * 2 + 4096];
static size_t	g_out_len;

/* The events, kept and written at once (never through the wrapped write). */
static void	out(const void *data, size_t n)
{
	if (g_out_len + n > sizeof(g_out))
		n = sizeof(g_out) - g_out_len;
	memcpy(g_out + g_out_len, data, n);
	g_out_len += n;
}

static void	outf(const char *fmt, ...)
{
	char	line[1200];
	va_list	ap;
	int		n;

	va_start(ap, fmt);
	n = vsnprintf(line, sizeof(line), fmt, ap);
	va_end(ap);
	if (n > 0)
		out(line, (size_t)n < sizeof(line) ? (size_t)n : sizeof(line) - 1);
}

static void	flush(void)
{
	size_t	done;
	ssize_t	n;

	done = 0;
	while (done < g_out_len)
	{
		n = __real_write(1, g_out + done, g_out_len - done);
		if (n <= 0)
			break ;
		done += (size_t)n;
	}
	g_out_len = 0;
}

/* What ft_printf writes on fd 1 is kept; a write made to fail returns -1. */
ssize_t	__wrap_write(int fd, const void *buf, size_t n)
{
	size_t	keep;

	g_writes++;
	/* A write of nothing writes nothing: it cannot fail. */
	if (n > 0 && (g_write_fail_all || (g_write_fail_at != 0 && g_writes == g_write_fail_at)))
	{
		errno = EIO;
		return (-1);
	}
	if (fd != 1)
		return (__real_write(fd, buf, n));
	/* A negative size (an int -1 given as a size_t): the real write fails too. */
	if ((ssize_t)n < 0)
	{
		errno = EINVAL;
		return (-1);
	}
	keep = n;
	if (g_got_len + keep > sizeof(g_got))
		keep = sizeof(g_got) - g_got_len;
	memcpy(g_got + g_got_len, buf, keep);
	g_got_len += keep;
	return ((ssize_t)n);
}

void	lft_report(char kind, const char *msg)
{
	outf("M %d %c %s\n", g_case, kind, msg);
	flush();
	_exit(0);
}

void	lft_report_fmt(char kind, const char *fmt, ...)
{
	char	buf[1024];
	va_list	ap;

	va_start(ap, fmt);
	vsnprintf(buf, sizeof(buf), fmt, ap);
	va_end(ap);
	lft_report(kind, buf);
}

void	pfmt_begin(void)
{
	g_got_len = 0;
	g_writes = 0;
	g_mallocs_before = lft_malloc_calls();
}

/* Written at once: if printf itself crashes on the case, what ft_printf did is known. */
void	pfmt_end(int ret)
{
	outf("G %d %d %zu\n", g_case, ret, g_got_len);
	out(g_got, g_got_len);
	out("\n", 1);
	flush();
}

void	pfmt_expected(int ret)
{
	size_t	len;

	len = ret < 0 ? 0 : (size_t)ret;
	if (len >= g_expected_size)
		len = g_expected_size - 1;
	outf("E %d %d %zu\n", g_case, ret, len);
	out(g_expected, len);
	out("\n", 1);
}

/* A process ft_printf forks gets no alarm, and its writes made to fail never
** reach a pipe (no SIGPIPE): it could spin for ever, holding the pipes of the
** tester. A limit of CPU time is kept across fork: past the timeout and 1 s,
** SIGKILL (the soft limit is the hard one: no SIGXCPU, no core). The case
** itself reaches its alarm first: its CPU time never runs ahead of the clock.
** A smaller limit of the user is kept, at the same moment: zsh's `ulimit -t`
** sets the soft one only, which a limit set again would raise. The hard limit
** is never below the soft one: it is only lowered, setrlimit cannot fail. */
static void	limit_cpu(int timeout)
{
	struct rlimit	cpu;
	rlim_t			limit;

	limit = (rlim_t)timeout + 1;
	if (getrlimit(RLIMIT_CPU, &cpu) == 0 && cpu.rlim_cur != RLIM_INFINITY
		&& cpu.rlim_cur < limit)
		limit = cpu.rlim_cur;
	cpu.rlim_cur = limit;
	cpu.rlim_max = limit;
	setrlimit(RLIMIT_CPU, &cpu);
}

static void	run_one(int i, int timeout)
{
	g_case = i;
	alarm((unsigned int)timeout);
	limit_cpu(timeout);
	lft_install_fault_handler();
	g_cases[i]();
	outf("S %d mallocs=%ld writes=%ld\n", i, lft_malloc_calls() - g_mallocs_before, g_writes);
	lft_check_leaks();
	flush();
	_exit(0);
}

static const char	*signal_name(int sig)
{
	static char	other[32];

	if (sig == SIGSEGV)
		return ("SIGSEGV");
	if (sig == SIGBUS)
		return ("SIGBUS");
	if (sig == SIGABRT)
		return ("SIGABRT");
	if (sig == SIGFPE)
		return ("SIGFPE");
	if (sig == SIGILL)
		return ("SIGILL");
	snprintf(other, sizeof(other), "signal %d", sig);
	return (other);
}

static void	usage(void)
{
	fprintf(stderr, "usage: harness [--fail-malloc K] [--fail-write K] [--timeout S] [--lang fr] run FROM TO\n"
		"  S: whole seconds, 1 or more\n");
	exit(2);
}

/* A whole number of seconds, 1 or more, else the usage: 0 (or what atoi
** reads as 0, "0.5", "abc") would give alarm(0), no timeout at all. */
static int	seconds(const char *text)
{
	char	*end;
	long	value;

	errno = 0;
	value = strtol(text, &end, 10);
	if (end == text || *end != '\0' || errno != 0 || value < 1 || value > INT_MAX)
		usage();
	return ((int)value);
}

int	main(int argc, char **argv)
{
	int		i;
	int		from;
	int		to;
	int		timeout;
	int		status;
	int		in_a_row;
	int		max_timeouts;
	pid_t	pid;

	timeout = 5;
	max_timeouts = 5;
	in_a_row = 0;
	i = 1;
	while (i + 1 < argc && strncmp(argv[i], "--", 2) == 0)
	{
		if (strcmp(argv[i], "--fail-malloc") == 0)
			lft_fail_malloc_at(atol(argv[i + 1]));
		else if (strcmp(argv[i], "--fail-write") == 0)
		{
			g_write_fail_at = atol(argv[i + 1]);
			g_write_fail_all = g_write_fail_at == 0;
		}
		else if (strcmp(argv[i], "--timeout") == 0)
			timeout = seconds(argv[i + 1]);
		else if (strcmp(argv[i], "--max-timeouts") == 0)
			max_timeouts = atoi(argv[i + 1]);
		else if (strcmp(argv[i], "--lang") == 0)
			lft_en = strcmp(argv[i + 1], "fr") != 0;
		else
			usage();
		i += 2;
	}
	if (i + 2 >= argc || strcmp(argv[i], "run") != 0)
		usage();
	from = atoi(argv[i + 1]);
	to = atoi(argv[i + 2]);
	if (from < 0)
		from = 0;
	if (to > g_case_count)
		to = g_case_count;
	for (i = from; i < to; i++)
	{
		if (max_timeouts > 0 && in_a_row >= max_timeouts)
		{
			outf("A %d\n", i);
			flush();
			continue ;
		}
		pid = fork();
		if (pid == 0)
			run_one(i, timeout);
		if (pid < 0 || waitpid(pid, &status, 0) < 0)
		{
			outf("M %d X fork\n", i);
			flush();
			continue ;
		}
		in_a_row = WIFSIGNALED(status) && WTERMSIG(status) == SIGALRM ? in_a_row + 1 : 0;
		if (WIFSIGNALED(status) && WTERMSIG(status) == SIGALRM)
			outf("T %d\n", i);
		else if (WIFSIGNALED(status))
			outf("K %d %s\n", i, signal_name(WTERMSIG(status)));
		flush();
	}
	return (0);
}
