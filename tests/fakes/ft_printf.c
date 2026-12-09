/* A fake ft_printf for the tests of Printerator: it formats with vsnprintf, a
** function the subject forbids, so it can never be handed in. FAKE_MODE
** breaks it in one way:
**   0 good             1 0x0 for a NULL %p     2 returns one too many
**   3 leaks            4 crashes on (null)     5 no flags (mandatory only)
**   6 ignores write errors                     7 mallocs, checked
**   8 mallocs, not checked                     9 loops on %c
**   10 writes on the standard error for ever on %c
**   11 on "hello", forks a child that writes as long as its writes fail: for
**      ever with every write made to fail */
#define _GNU_SOURCE
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "ft_printf.h"
#include "fake_mode.h"

#define SIZE 100000

static void	strip_flags(const char *format, char *out)
{
	while (*format)
	{
		*out++ = *format;
		if (*format++ == '%')
			while (*format && strchr("-0.# +123456789", *format))
				format++;
	}
	*out = 0;
}

static int	replace(char *buffer, int n, const char *from, const char *to)
{
	char	*at;
	size_t	a;
	size_t	b;

	a = strlen(from);
	b = strlen(to);
	while ((at = memmem(buffer, n, from, a)) != NULL)
	{
		memmove(at + b, at + a, buffer + n - (at + a));
		memcpy(at, to, b);
		n += (int)b - (int)a;
	}
	return (n);
}

int	ft_printf(const char *format, ...)
{
	static char	buffer[SIZE];
	char		stripped[4096];
	char		*out;
	va_list		ap;
	int			n;

	if (FAKE_MODE == 9 && strstr(format, "%c"))
		while (1)
			;
	if (FAKE_MODE == 10 && strstr(format, "%c"))
		while (write(2, buffer, 4096) > 0)
			;
	if (FAKE_MODE == 11 && strcmp(format, "hello") == 0 && fork() == 0)
	{
		while (write(1, "x", 1) < 0)
			;
		_exit(0);
	}
	if (FAKE_MODE == 5)
	{
		strip_flags(format, stripped);
		format = stripped;
	}
	va_start(ap, format);
	n = vsnprintf(buffer, SIZE, format, ap);
	va_end(ap);
	if (n >= SIZE)
		n = SIZE - 1;
	if (FAKE_MODE == 1)
		n = replace(buffer, n, "(nil)", "0x0");
	if (FAKE_MODE == 4 && memmem(buffer, n, "(null)", 6))
		*(volatile int *)0 = 0;
	if (FAKE_MODE == 3)
		malloc(16);
	out = buffer;
	if (FAKE_MODE == 7 || FAKE_MODE == 8)
	{
		out = malloc(n + 1);
		if (FAKE_MODE == 7 && out == NULL)
			return (-1);
		memcpy(out, buffer, n);
	}
	if (write(1, out, n) < 0 && FAKE_MODE != 6)
		n = -1;
	if (out != buffer)
		free(out);
	return (FAKE_MODE == 2 ? n + 1 : n);
}
