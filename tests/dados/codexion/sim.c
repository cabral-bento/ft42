#include "codexion.h"
#include <stdio.h>
#include <sys/time.h>
#include <unistd.h>

long	now_ms(void)
{
	struct timeval	tv;

	gettimeofday(&tv, NULL);
	return (tv.tv_sec * 1000L + tv.tv_usec / 1000);
}

int	stopped(t_sim *s)
{
	int	r;

	pthread_mutex_lock(&s->state);
	r = s->stop;
	pthread_mutex_unlock(&s->state);
	return (r);
}

void	logs(t_sim *s, int id, const char *msg)
{
	pthread_mutex_lock(&s->print);
	if (!stopped(s))
		printf("%ld %d %s\n", now_ms() - s->start, id, msg);
	pthread_mutex_unlock(&s->print);
}

static void	nap(t_sim *s, long ms)
{
	long	end;

	end = now_ms() + ms;
	while (now_ms() < end && !stopped(s))
		usleep(500);
}

/* heap de pedidos: o menor (prio, coder) no topo */
static int	less(t_req a, t_req b)
{
	if (a.prio != b.prio)
		return (a.prio < b.prio);
	return (a.coder < b.coder);
}

static void	push(t_dongle *d, t_req r)
{
	int		i;
	t_req	t;

	i = d->n++;
	d->heap[i] = r;
	while (i > 0 && less(d->heap[i], d->heap[(i - 1) / 2]))
	{
		t = d->heap[i];
		d->heap[i] = d->heap[(i - 1) / 2];
		d->heap[(i - 1) / 2] = t;
		i = (i - 1) / 2;
	}
}

static void	pop(t_dongle *d)
{
	int		i;
	int		c;
	t_req	t;

	d->heap[0] = d->heap[--d->n];
	i = 0;
	while (1)
	{
		c = 2 * i + 1;
		if (c >= d->n)
			break ;
		if (c + 1 < d->n && less(d->heap[c + 1], d->heap[c]))
			c++;
		if (!less(d->heap[c], d->heap[i]))
			break ;
		t = d->heap[i];
		d->heap[i] = d->heap[c];
		d->heap[c] = t;
		i = c;
	}
}

static long	priority(t_coder *c)
{
	t_sim	*s;
	long	p;

	s = c->sim;
	pthread_mutex_lock(&s->state);
	if (s->edf)
		p = c->last_start + s->burnout;
	else
		p = s->seq++;
	pthread_mutex_unlock(&s->state);
	return (p);
}

static int	take(t_coder *c, t_dongle *d, long prio)
{
	t_req	r;
	int		ok;

	r.prio = prio;
	r.coder = c->id;
	pthread_mutex_lock(&d->m);
	push(d, r);
	while (!stopped(c->sim) && (d->held || d->heap[0].coder != c->id
			|| now_ms() < d->free_at))
	{
		pthread_mutex_unlock(&d->m);
		usleep(200);
		pthread_mutex_lock(&d->m);
	}
	ok = !stopped(c->sim);
	if (ok)
		d->held = 1;

	{
		int	i;

		i = 0;
		while (i < d->n && d->heap[i].coder != c->id)
			i++;
		if (i == 0)
			pop(d);
		else if (i < d->n)
		{
			d->heap[i].prio = -1;
			while (i > 0)
			{
				r = d->heap[i];
				d->heap[i] = d->heap[(i - 1) / 2];
				d->heap[(i - 1) / 2] = r;
				i = (i - 1) / 2;
			}
			pop(d);
		}
	}
	pthread_mutex_unlock(&d->m);
	if (ok)
		logs(c->sim, c->id, "has taken a dongle");
	return (ok);
}

static void	give(t_sim *s, t_dongle *d)
{
	pthread_mutex_lock(&d->m);
	d->held = 0;
	d->free_at = now_ms() + s->cooldown;
	pthread_mutex_unlock(&d->m);
}

void	*coder_run(void *arg)
{
	t_coder		*c;
	t_sim		*s;
	t_dongle	*a;
	t_dongle	*b;
	long		prio;

	c = arg;
	s = c->sim;
	a = &s->dongles[c->id - 1];
	b = &s->dongles[c->id % s->n];
	if (a > b)
	{
		a = b;
		b = &s->dongles[c->id - 1];
	}
	if (s->n == 1)
	{
		prio = priority(c);
		if (take(c, a, prio))
		{
			while (!stopped(s))
				usleep(500);
			give(s, a);
		}
		return (NULL);
	}
	while (!stopped(s))
	{
		prio = priority(c);
		if (!take(c, a, prio))
			break ;
		if (!take(c, b, prio))
		{
			give(s, a);
			break ;
		}
		pthread_mutex_lock(&s->state);
		c->last_start = now_ms();
		pthread_mutex_unlock(&s->state);
		logs(s, c->id, "is compiling");
		/* counted once it is said: the last one stops everybody */
		pthread_mutex_lock(&s->state);
		c->compiles++;
		pthread_mutex_unlock(&s->state);
		nap(s, s->compile);
		give(s, a);
		give(s, b);
		logs(s, c->id, "is debugging");
		nap(s, s->debug);
		logs(s, c->id, "is refactoring");
		nap(s, s->refactor);
	}
	return (NULL);
}

void	monitor(t_sim *s)
{
	int		i;
	int		done;

	while (1)
	{
		done = s->required > 0;
		i = -1;
		while (++i < s->n)
		{
			pthread_mutex_lock(&s->print);
			pthread_mutex_lock(&s->state);
			if (now_ms() - s->coders[i].last_start >= s->burnout)
			{
				printf("%ld %d burned out\n", now_ms() - s->start, i + 1);
				s->stop = 1;
			}
			if (s->coders[i].compiles < s->required)
				done = 0;
			if (s->stop)
			{
				pthread_mutex_unlock(&s->state);
				pthread_mutex_unlock(&s->print);
				return ;
			}
			pthread_mutex_unlock(&s->state);
			pthread_mutex_unlock(&s->print);
		}
		if (done)
		{
			pthread_mutex_lock(&s->state);
			s->stop = 1;
			pthread_mutex_unlock(&s->state);
			return ;
		}
		usleep(500);
	}
}
