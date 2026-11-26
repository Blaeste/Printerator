/* What the test program of Printerator shares with the memory engine of libfterator. */
#ifndef PRINTERATOR_H
# define PRINTERATOR_H

# include <stddef.h>
# include <sys/types.h>

/* 1 for English messages (the default), 0 for French (--lang fr). */
extern int	lft_en;

# define TR(fr, en) (lft_en ? (en) : (fr))

/* The function under test, from the library of the student. */
int		ft_printf(const char *format, ...);

/* The memory engine (alloc.c). */
void	lft_fail_malloc_at(long call);
long	lft_malloc_calls(void);
long	lft_live_blocks(void);
void	lft_check_leaks(void);

/* The test program (harness.c): a case runs ft_printf, then snprintf with the same arguments. */
typedef void	(*t_case)(void);
extern char		g_expected[];
extern size_t	g_expected_size;
void	pfmt_begin(void);
void	pfmt_end(int ret);
void	pfmt_expected(int ret);

/* RUN(format, args...): ft_printf captured, then what printf would print, in that order. */
# define RUN(...) do { pfmt_begin(); pfmt_end(ft_printf(__VA_ARGS__)); \
	pfmt_expected(snprintf(g_expected, g_expected_size, __VA_ARGS__)); } while (0)

/* The cases (cases.c, written by Printerator for each run). */
extern const t_case	g_cases[];
extern const int	g_case_count;

#endif
