#ifndef CODEXION_H
# define CODEXION_H

# include <pthread.h>

typedef struct s_req
{
	long	prio;
	int		coder;
}	t_req;

typedef struct s_dongle
{
	pthread_mutex_t	m;
	pthread_cond_t	c;
	int				held;
	long			free_at;
	t_req			*heap;
	int				n;
}	t_dongle;

typedef struct s_sim	t_sim;

typedef struct s_coder
{
	int			id;
	long		last_start;
	int			compiles;
	pthread_t	th;
	t_sim		*sim;
}	t_coder;

struct s_sim
{
	int				n;
	long			burnout;
	long			compile;
	long			debug;
	long			refactor;
	int				required;
	long			cooldown;
	int				edf;
	long			start;
	long			seq;
	int				stop;
	pthread_mutex_t	state;
	pthread_mutex_t	print;
	t_dongle		*dongles;
	t_coder			*coders;
};

long	now_ms(void);
int		stopped(t_sim *s);
void	logs(t_sim *s, int id, const char *msg);
void	*coder_run(void *arg);
void	monitor(t_sim *s);

#endif
