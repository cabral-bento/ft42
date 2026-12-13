#include "codexion.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int	parse(const char *s, long *out)
{
	long	v;

	v = 0;
	if (!*s)
		return (0);
	while (*s)
	{
		if (*s < '0' || *s > '9')
			return (0);
		v = v * 10 + (*s++ - '0');
		if (v > 2147483647)
			return (0);
	}
	*out = v;
	return (1);
}

static int	setup(t_sim *s, char **av)
{
	long	v[7];
	int		i;

	i = -1;
	while (++i < 7)
		if (!parse(av[i + 1], &v[i]))
			return (0);
	if (v[0] < 1 || (strcmp(av[8], "fifo") && strcmp(av[8], "edf")))
		return (0);
	memset(s, 0, sizeof(*s));
	s->n = v[0];
	s->burnout = v[1];
	s->compile = v[2];
	s->debug = v[3];
	s->refactor = v[4];
	s->required = v[5];
	s->cooldown = v[6];
	s->edf = !strcmp(av[8], "edf");
	return (1);
}

int	main(int ac, char **av)
{
	t_sim	s;
	int		i;

	if (ac != 9 || !setup(&s, av))
	{
		fprintf(stderr, "Error\n");
		return (1);
	}
	s.dongles = malloc(s.n * sizeof(t_dongle));
	s.coders = malloc(s.n * sizeof(t_coder));
	memset(s.dongles, 0, s.n * sizeof(t_dongle));
	memset(s.coders, 0, s.n * sizeof(t_coder));
	pthread_mutex_init(&s.state, NULL);
	pthread_mutex_init(&s.print, NULL);
	i = -1;
	while (++i < s.n)
	{
		pthread_mutex_init(&s.dongles[i].m, NULL);
		pthread_cond_init(&s.dongles[i].c, NULL);
		s.dongles[i].heap = malloc(s.n * sizeof(t_req));
		s.coders[i].id = i + 1;
		s.coders[i].sim = &s;
	}
	s.start = now_ms();
	i = -1;
	while (++i < s.n)
	{
		s.coders[i].last_start = s.start;
		pthread_create(&s.coders[i].th, NULL, coder_run, &s.coders[i]);
	}
	monitor(&s);
	i = -1;
	while (++i < s.n)
		pthread_join(s.coders[i].th, NULL);
	i = -1;
	while (++i < s.n)
	{
		pthread_mutex_destroy(&s.dongles[i].m);
		pthread_cond_destroy(&s.dongles[i].c);
		free(s.dongles[i].heap);
	}
	pthread_mutex_destroy(&s.state);
	pthread_mutex_destroy(&s.print);
	free(s.dongles);
	free(s.coders);
	return (0);
}
