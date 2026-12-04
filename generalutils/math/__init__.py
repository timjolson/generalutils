from scipy.optimize._differentialevolution import DifferentialEvolutionSolver
from math import ceil
import inspect
import os
from concurrent.futures import as_completed
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import numpy as np
from tqdm import tqdm

_DE_USES_RNG_KWARG = 'rng' in inspect.signature(DifferentialEvolutionSolver.__init__).parameters


def constrain(val, less_lim, more_lim):
    """Constrains a value to between provided limits.

    :param val: number, value to constrain
    :param more_lim: number, upper constraint
    :param less_lim: number, lower constraint
    :return: number
    """
    if val < less_lim:
        return less_lim
    elif val > more_lim:
        return more_lim
    else:
        return val


def rescale(val, in_low, in_high, out_low, out_high, outside='constrain'):
    """Rescales val in the input range in_low:in_high to the output range
    out_low:out_high.

    If result is outside the output range:
    outside='constrain' : return the value, limited to the range out_low:out_high
    outside='raise' : raise ValueError
    outside='mid' : return middle of output range (average of out_low and out_high)
    outside='ignore' : return result without limiting range
    outside= some value or None : return `outside`

    :param val: number, value to rescale to new range
    :param in_low: number, low end of input range
    :param in_high: number, high end of input range
    :param out_low: number, low end of output range
    :param out_high: number, high end of output range
    :param outside: any, see notes above
    :return: any, rescaled value or some provided object, see notes above
    """
    # calculate new value
    _ret = ((val - in_low) / (in_high - in_low)) * (out_high - out_low) + out_low

    # _ret is outside output range
    if _ret < out_low or _ret > out_high:
        # apply setting
        if isinstance(outside, str):
            if outside == 'constrain':
                return constrain(_ret, out_low, out_high)
            elif outside == 'mid':
                return (out_high + out_low) / 2  # return middle value
            elif outside == 'ignore':
                return _ret
            elif outside == 'raise':
                raise (
                    ValueError('Rescaling {} in {}:{} falls outside {}:{}'.format(
                        val, in_low, in_high, out_low, out_high)))
            else:
                raise ValueError(f"String `{outside}` is not recognized.")
        else:  # value provided
            return outside  # return provided 'outside' value

    # _ret is inside output range
    return _ret


def deadband(val, deadband, center=0.0, lower_deadband=None, smooth=False):
    """Applies a deadband to `val` about `center`. If `lower_deadband` is not provided,
    `deadband` is considered a magnitude around `center`.

    If `val` falls inside of deadband around `default`, returns `center`, otherwise returns `val`.

    :param val: number, value on which to ignore values within deadband
    :param deadband: positive number, range of values above `default` to ignore
    :param lower_deadband: positive number, range of values below `default` to ignore
    :param center: number, about which to apply deadband
    :param smooth: bool, whether to recalculate values for a smooth transition out of deadband zone
    :return: number, deadband filtered `val`
    """
    if lower_deadband is None:
        # take deadband as magnitude either direction
        lower_deadband = deadband

    if (center - lower_deadband) < val < (center + deadband):
        # value falls within deadband
        return center
    else:
        if smooth is True:
            if val > center:
                val -= deadband
            elif val < center:
                val += lower_deadband
            else:
                raise NotImplementedError("This should never occur")
        return val


def tuple_distance(X, Y):
    """Calculate euclidean distance between two tuples. Tuple lengths must match.

    :param X: (#, #, ..., #)
    :param Y: (#, #, ..., #)
    :return: float, sum of distances between each pair of elements
    """
    from math import sqrt

    if len(X) != len(Y):
        raise TypeError(f"Tuple lengths are unequal: {len(X)}!={len(Y)}")

    sum = 0
    for i in range(len(X)):
        sum += (X[i] - Y[i]) ** 2
    return sqrt(sum)


# def intersect_segment_circle(start, end, circle, fudge=0.0):
#     """
#     Test whether a line segment and circle intersect.
#     :param Entity start: The start of the line segment. (Needs X, Y attributes)
#     :param Entity end: The end of the line segment. (Needs X, Y attributes)
#     :param Entity circle: The circle to test against. (Needs X, Y, r attributes)
#     :param float fudge: A fudge factor; additional distance to leave between the segment and circle.
#     :return: True if intersects, False otherwise
#     :rtype: bool
#     """
#     # Derived with SymPy
#     # Parameterize the segment as start + t * (end - start),
#     # and substitute into the equation of a circle
#     # Solve for t
#     dx = end.X - start.X
#     dy = end.Y - start.Y
#
#     a = dx**2 + dy**2
#     b = -2 * (start.X**2 - start.X*end.X - start.X*circle.X + end.X*circle.X +
#               start.Y**2 - start.Y*end.Y - start.Y*circle.Y + end.Y*circle.Y)
#     c = (start.X - circle.X)**2 + (start.Y - circle.Y)**2
#
#     if a == 0.0:
#         # Start and end are the same point
#         return start.calculate_distance_between(circle) <= (circle.radius + fudge) ** 2
#
#     # Time along segment when closest to the circle (vertex of the quadratic)
#     t = min(-b / (2 * a), 1.0)
#     if t < 0:
#         return False
#
#     closest_x = start.X + dx * t
#     closest_y = start.Y + dy * t
#     closest_distance = Position(closest_x, closest_y).calculate_distance_between(circle)
#
#     return closest_distance <= (circle.radius + fudge) ** 2

# From MATLAB Project
# %% IntersectPipe.m
# % Tim Olson - timjolson@user.noreplay.github.com
# %
# % Detects intersection of a ray and circle (pipe)
# function [ p ] = IntersectPipe( v1, p1, c, d, show )
# % Pass in vector, it's startpoint, center height of pipe, diameter of pipe,
# % and whether or not to show calculated vectors
# % Returns coordinates of intersection
# % returns [0;-2] if no intersection
#
# % handle things coming in sideways
# if isequal([1,2],size(v1))
#     v1 = v1';
# end
# if isequal([1,2],size(p1))
#     p1 = p1';
# end
#
# % Projection lengths and such
# % http://doswa.com/2009/07/13/circle-segment-intersectioncollision.html
# v1 = v1./norm(v1); % incoming ray, unit vector
# temp = p1 - [0;c]; % vector between pipe center and start of v1
# proj = abs(temp'*v1); % project temp onto v1 = length along v1 at normal distance
# proj = proj*v1; % move along v1 by length proj
# pp = proj + p1; % projected point = previous vector + startpoint of v1
# perp = -pp + [0;c]; % vector from pipe center to projected point
# len = norm(perp); % length of perp
#
# if show
#     % Plot perpendicular vector
#     PlotVector(perp,pp,'k-.');
#     % Plot projection point
#     plot(pp(1),pp(2),'ko');
# end
#
# % Check for intersection
# % perpendicular vector length less than radius
# if len < d/2
#     p = pp;
# else
#     % return failure info
#     p = [0;-2];
# end
# end


class DESolver(DifferentialEvolutionSolver):
    __doc__ = str(DifferentialEvolutionSolver.__doc__) + \
              """
              Custom:
              state - kwargs dict to resume with DESolver(func, **state)
              X - copy of population
              Y - copy of function results (ordered same as population)
              y - best result (lowest energy)
              
              gen_callback(DESolver)
              feval_callback(DESolver, x, y, *args)
              
              """

    def __init__(self, func, bounds, args=(), **kwargs):
        if _DE_USES_RNG_KWARG and 'seed' in kwargs and 'rng' not in kwargs:
            kwargs['rng'] = kwargs.pop('seed')
        elif not _DE_USES_RNG_KWARG and 'rng' in kwargs and 'seed' not in kwargs:
            kwargs['seed'] = kwargs.pop('rng')

        # store standard things
        self.seed = kwargs.get('seed', kwargs.get('rng', None))
        self.workers = kwargs.get('workers', 1)

        # change `polish` default to False
        kwargs.setdefault('polish', False)

        # store things needed to continue from a saved state (that don't pass to original class)
        nrg = kwargs.pop('nrg', None)
        nfev = kwargs.pop('nfev', 0)
        constraint_violation = kwargs.pop('constraint_violation', None)
        feasible = kwargs.pop('feasible', None)

        def _func(parameters, *args):
            rv = func(parameters, *args)
            if self._nfev <= self.num_population_members:
                self._nfev += 1     # nfev does not get updated during initial population eval
            self.feval_callback(self, parameters, rv, *args)
            return rv

        super().__init__(_func, bounds, args, **kwargs)

        if nrg is not None:
            self.population_energies[:] = nrg[:]

        self._nfev = nfev or 0
        self._inited = nfev >= self.num_population_members

        if constraint_violation is not None:
            self.constraint_violation = np.asarray(constraint_violation)
        if feasible is not None:
            self.feasible = np.asarray(feasible)

    def feval_callback(self, parameters, rv, *args):
        return None

    def gen_callback(self):
        return None

    def _calculate_population_energies(self, population):
        rv = super()._calculate_population_energies(population)
        if self._inited is False:
            # must subtract eval count, since we manually count up inside function
            self._nfev -= self.num_population_members
            self._inited = True
        return rv

    def __next__(self):
        __doc__ = DifferentialEvolutionSolver.__next__.__doc__ + "\nCustom:\nAdditionally calls gen_callback()"
        x, nrg = DifferentialEvolutionSolver.__next__(self)
        self.gen_callback()
        return x, nrg

    @property
    def state(self):
        return dict(
            nfev=self._nfev,
            popsize=int(self.num_population_members / self.parameter_count),
            bounds=self.limits.T.tolist(),
            maxiter=self.maxiter,
            maxfun=self.maxfun,
            mutation=list(self.scale) if hasattr(self.scale, '__iter__') else self.scale,
            recombination=self.cross_over_probability,
            tol=self.tol,
            atol=self.atol,
            strategy=self.strategy,
            seed=self.seed,
            polish=bool(self.polish),
            disp=bool(self.disp),
            updating=self._updating,
            workers=self.workers,
            init=self.X.tolist(),
            nrg=self.population_energies.T.tolist(),
            constraints=list(self.constraints),
            constraint_violation=self.constraint_violation.tolist() if isinstance(self.constraint_violation, np.ndarray) \
                else self.constraint_violation,
            feasible=list(map(bool, self.feasible))
        ).copy()

    @property
    def X(self):
        """The current population without internal scaling"""
        return self._scale_parameters(self.population)

    @property
    def Y(self):
        """The current population energies"""
        return self.population_energies.copy()

    @property
    def y(self):
        """The current best energy"""
        return self.population_energies[0]


class DESolver_Enhanced(DifferentialEvolutionSolver):
    __doc__ = str(DifferentialEvolutionSolver.__doc__) + \
              """
              Enhanced:
              state - kwargs dict to resume with DESolver_Enhanced(func, **state)
              X - copy of population
              Y - copy of function results (ordered same as population)
              y - best result (lowest energy)
              state['rng_state'] - RNG state for deterministic save/resume continuity
              state['state_version'] - version marker for saved state format
              state['best_energy_by_feval'] - best energy trend by function evaluations
              state['best_energy_by_generation'] - best energy trend by generation
              
              gen_callback(DESolver_Enhanced)
              feval_callback(DESolver_Enhanced, x, y, *args)
              """

    def __init__(self, func, bounds, args=(), **kwargs):
        # Parallel worker configuration is enhanced-class-only; it is kept separate
        # from SciPy's workers argument so state and worker mode can be resumed independently.
        worker_mode = kwargs.pop('worker_mode', None)
        worker_count = kwargs.pop('worker_count', None)
        self._worker_executor = None
        self._workers_map_callable = None
        self._pending_futures = []
        self._last_worker_results = []
        # deferred_state contains an interrupted generation's trial population and
        # any completed trial energies, allowing an incomplete batch to be resumed.
        self._deferred_state = kwargs.pop('deferred_state', None)
        best_energy_by_feval = kwargs.pop('best_energy_by_feval', None)
        best_energy_by_generation = kwargs.pop('best_energy_by_generation', None)
        generation_index = kwargs.pop('generation_index', None)
        best_energy_seen = kwargs.pop('best_energy_seen', None)
        # Trend histories are recorded independently of the SciPy population state.
        self.best_energy_by_feval = []
        self.best_energy_by_generation = []
        self._generation_index = 0
        self._best_energy_seen = np.inf

        if worker_mode is not None and kwargs.get('workers', 1) != 1:
            raise ValueError("Provide either workers or worker_mode/worker_count, not both.")

        if _DE_USES_RNG_KWARG and 'seed' in kwargs and 'rng' not in kwargs:
            kwargs['rng'] = kwargs.pop('seed')
        elif not _DE_USES_RNG_KWARG and 'rng' in kwargs and 'seed' not in kwargs:
            kwargs['seed'] = kwargs.pop('rng')

        # store standard things
        self.seed = kwargs.get('seed', kwargs.get('rng', None))
        self.worker_mode = worker_mode
        self.worker_count = worker_count

        # Preserve the enhanced solver's existing default: SciPy polishing is off
        # unless the caller explicitly enables it.
        kwargs.setdefault('polish', False)

        # Remove enhanced/SciPy-extra state keys before constructing the SciPy base
        # so these values can be restored after population and RNG initialization.
        nrg = kwargs.pop('nrg', None)
        nfev = kwargs.pop('nfev', None)
        constraint_violation = kwargs.pop('constraint_violation', None)
        feasible = kwargs.pop('feasible', None)
        rng_state = kwargs.pop('rng_state', None)
        kwargs.pop('state_version', None)
        random_population_index = kwargs.pop('random_population_index', None)
        inited = kwargs.pop('inited', None)
        dither = kwargs.pop('dither', None)
        if dither is not None:
            kwargs['mutation'] = tuple(dither)

        if self.worker_mode is not None:
            kwargs['updating'] = 'deferred'
            self._configure_parallel_workers()
            kwargs['workers'] = self._workers_map_callable
            self.workers = 1
        else:
            self.workers = kwargs.get('workers', 1)

        super().__init__(func, bounds, args, **kwargs)

        if nrg is not None:
            self.population_energies[:] = nrg[:]
        if nfev is not None:
            self._nfev = nfev
        if constraint_violation is not None:
            self.constraint_violation = np.asarray(constraint_violation)
        if feasible is not None:
            self.feasible = np.asarray(feasible)
        if random_population_index is not None:
            self._random_population_index = np.asarray(random_population_index, dtype=int)
        if inited is not None:
            self._inited = bool(inited)
        elif not hasattr(self, '_inited'):
            self._inited = True
        if dither is not None:
            self.dither = list(dither)
        if rng_state is not None:
            self._set_rng_state(rng_state)
        if self._deferred_state is not None:
            self._deferred_state = self._deserialize_deferred_state(self._deferred_state)
        self._restore_energy_tracking_state(
            best_energy_by_feval=best_energy_by_feval,
            best_energy_by_generation=best_energy_by_generation,
            generation_index=generation_index,
            best_energy_seen=best_energy_seen,
        )

    def _configure_parallel_workers(self):
        mode = str(self.worker_mode).lower()
        max_workers = self.worker_count or (os.cpu_count() or 1)
        if max_workers < 1:
            raise ValueError("worker_count must be >= 1")
        self.worker_count = int(max_workers)

        if mode in ('thread', 'threads'):
            self.worker_mode = 'threads'
            # Thread workers share process memory and are useful for I/O-bound objectives.
            self._worker_executor = ThreadPoolExecutor(max_workers=self.worker_count)
        elif mode in ('process', 'processes'):
            self.worker_mode = 'processes'
            # Process workers isolate objective execution and are useful for CPU-bound objectives.
            self._worker_executor = ProcessPoolExecutor(max_workers=self.worker_count)
        else:
            raise ValueError("worker_mode must be one of: 'threads', 'processes'")

        self._workers_map_callable = self._worker_map

    def _worker_map(self, fn, iterable):
        # Materializing all futures before reporting is intentional: this path is used
        # where SciPy requests a complete mapped batch, but individual iterations wait
        # for every result before proceeding.
        futures = [self._worker_executor.submit(fn, item) for item in iterable]
        self._pending_futures = futures
        try:
            results = [future.result() for future in futures]
        finally:
            self._pending_futures = []
        self._last_worker_results = list(results)
        return results

    def close_workers(self):
        for future in list(getattr(self, '_pending_futures', [])):
            try:
                future.cancel()
            except Exception:
                pass
        self._pending_futures = []
        executor = getattr(self, '_worker_executor', None)
        if executor is not None:
            self._worker_executor.shutdown(wait=True, cancel_futures=False)
            self._worker_executor = None
            self._workers_map_callable = None

    def feval_callback(self, parameters, rv, *args):
        return None

    def gen_callback(self):
        return None

    def _restore_energy_tracking_state(
            self,
            best_energy_by_feval=None,
            best_energy_by_generation=None,
            generation_index=None,
            best_energy_seen=None,
    ):
        self.best_energy_by_feval = list(best_energy_by_feval or [])
        self.best_energy_by_generation = list(best_energy_by_generation or [])
        self._generation_index = int(generation_index) if generation_index is not None else len(self.best_energy_by_generation)

        if best_energy_seen is not None:
            self._best_energy_seen = float(best_energy_seen)
        elif len(self.best_energy_by_feval) > 0:
            self._best_energy_seen = float(self.best_energy_by_feval[-1]['best'])
        else:
            finite = self.population_energies[np.isfinite(self.population_energies)]
            self._best_energy_seen = float(np.min(finite)) if finite.size else np.inf

    def _track_best_energy_feval(self, rv):
        # Update at the moment an evaluation completes, not only after its generation
        # has finished, so worker and interruption timing are represented accurately.
        rv = float(rv)
        if np.isfinite(rv):
            self._best_energy_seen = min(float(self._best_energy_seen), rv)
        self.best_energy_by_feval.append(dict(nfev=int(self._nfev), best=float(self._best_energy_seen)))

    def _track_best_energy_generation(self):
        # Captures the best population energy at the end of a generation.
        self._generation_index += 1
        self.best_energy_by_generation.append(
            dict(
                generation=int(self._generation_index),
                nfev=int(self._nfev),
                best=float(self.population_energies[0]),
            )
        )

    @staticmethod
    def _serialize_deferred_state(state):
        if state is None:
            return None
        return dict(
            trial_pop=np.asarray(state['trial_pop']).tolist(),
            feasible=np.asarray(state['feasible']).tolist(),
            cv=np.asarray(state['cv']).tolist(),
            trial_energies=np.asarray(state['trial_energies']).tolist(),
        )

    @staticmethod
    def _deserialize_deferred_state(state):
        if state is None:
            return None
        return dict(
            trial_pop=np.asarray(state['trial_pop']),
            feasible=np.asarray(state['feasible'], dtype=bool),
            cv=np.asarray(state['cv']),
            trial_energies=np.asarray(state['trial_energies']),
        )

    def _evaluate_indices(self, population, indices, energies):
        if len(indices) == 0:
            return

        # Respect an active maxfun budget even when a saved checkpoint contains more
        # unfinished trial/evaluation entries than the restored solver is allowed.
        if np.isfinite(self.maxfun):
            budget = int(max(self.maxfun - self._nfev, 0))
            if budget <= 0:
                return
            indices = indices[:budget]

        parameters_pop = self._scale_parameters(population)

        if self.worker_mode is None:
            for idx in indices:
                rv = self.func(parameters_pop[idx])
                energies[idx] = rv
                self._nfev += 1
                self._track_best_energy_feval(rv)
                self.feval_callback(self, parameters_pop[idx], rv, *self.args)
            return

        pending = {}
        processed = set()
        try:
            for idx in indices:
                fut = self._worker_executor.submit(self.func, parameters_pop[idx])
                pending[fut] = idx
            self._pending_futures = list(pending.keys())

            # Reporting as futures complete preserves partial work and callback timing.
            # Completed energies are written immediately rather than waiting for the batch
            # to finish or for the next generation to update the population.
            for fut in as_completed(pending):
                idx = pending[fut]
                rv = fut.result()
                energies[idx] = rv
                self._nfev += 1
                self._track_best_energy_feval(rv)
                self.feval_callback(self, parameters_pop[idx], rv, *self.args)
                processed.add(fut)
        except KeyboardInterrupt:
            for fut, idx in pending.items():
                if fut in processed:
                    continue
                if fut.done():
                    rv = fut.result()
                    energies[idx] = rv
                    self._nfev += 1
                    self._track_best_energy_feval(rv)
                    self.feval_callback(self, parameters_pop[idx], rv, *self.args)
                    processed.add(fut)
            for fut in pending:
                if fut not in processed:
                    fut.cancel()
            self._pending_futures = [f for f in pending if not f.done()]
            self._last_worker_results = [energies[pending[f]] for f in processed]
            raise
        finally:
            if len(processed) == len(pending):
                self._pending_futures = []
                self._last_worker_results = [energies[pending[f]] for f in pending]

    def __next__(self):
        if np.any(np.isinf(self.population_energies)):
            self.feasible, self.constraint_violation = (
                self._calculate_population_feasibilities(self.population))

            init_indices = np.where(self.feasible & np.isinf(self.population_energies))[0].tolist()
            self._evaluate_indices(self.population, init_indices, self.population_energies)

            if np.any(np.isinf(self.population_energies[self.feasible])):
                raise KeyboardInterrupt

            self._promote_lowest_energy()

        if self.dither is not None:
            self.scale = self.random_number_generator.uniform(self.dither[0], self.dither[1])

        if self._updating == 'immediate':
            for candidate in range(self.num_population_members):
                if self._nfev > self.maxfun:
                    raise StopIteration

                trial = self._mutate(candidate)
                self._ensure_constraint(trial)
                parameters = self._scale_parameters(trial)

                if self._wrapped_constraints:
                    cv = self._constraint_violation_fn(parameters)
                    feasible = False
                    energy = np.inf
                    if not np.sum(cv) > 0:
                        feasible = True
                        energy = self.func(parameters)
                        self._nfev += 1
                        self._track_best_energy_feval(energy)
                else:
                    feasible = True
                    cv = np.atleast_2d([0.])
                    energy = self.func(parameters)
                    self._nfev += 1
                    self._track_best_energy_feval(energy)

                self.feval_callback(self, parameters, energy, *self.args)

                if self._accept_trial(energy, feasible, cv,
                                      self.population_energies[candidate],
                                      self.feasible[candidate],
                                      self.constraint_violation[candidate]):
                    self.population[candidate] = trial
                    self.population_energies[candidate] = np.squeeze(energy)
                    self.feasible[candidate] = feasible
                    self.constraint_violation[candidate] = cv

                    if self._accept_trial(energy, feasible, cv,
                                          self.population_energies[0],
                                          self.feasible[0],
                                          self.constraint_violation[0]):
                        self._promote_lowest_energy()

        elif self._updating == 'deferred':
            if self._nfev >= self.maxfun:
                raise StopIteration

            if self._deferred_state is None:
                trial_pop = self._mutate_many(np.arange(self.num_population_members))
                self._ensure_constraint(trial_pop)
                feasible, cv = self._calculate_population_feasibilities(trial_pop)
                trial_energies = np.full(self.num_population_members, np.inf)
                self._deferred_state = dict(
                    trial_pop=trial_pop,
                    feasible=feasible,
                    cv=cv,
                    trial_energies=trial_energies,
                )

            trial_pop = self._deferred_state['trial_pop']
            feasible = self._deferred_state['feasible']
            cv = self._deferred_state['cv']
            trial_energies = self._deferred_state['trial_energies']

            remaining = np.where(feasible & np.isinf(trial_energies))[0].tolist()
            self._evaluate_indices(trial_pop, remaining, trial_energies)

            if np.any(np.isinf(trial_energies[feasible])):
                raise KeyboardInterrupt

            loc = [self._accept_trial(*val) for val in
                   zip(trial_energies, feasible, cv, self.population_energies,
                       self.feasible, self.constraint_violation)]
            loc = np.array(loc)
            self.population = np.where(loc[:, np.newaxis], trial_pop, self.population)
            self.population_energies = np.where(loc, trial_energies, self.population_energies)
            self.feasible = np.where(loc, feasible, self.feasible)
            self.constraint_violation = np.where(loc[:, np.newaxis], cv, self.constraint_violation)

            self._promote_lowest_energy()
            self._deferred_state = None

        x, nrg = self.x, self.population_energies[0]
        self._track_best_energy_generation()
        self.gen_callback()
        return x, nrg

    def solve(self):
        try:
            return super().solve()
        finally:
            self.close_workers()

    def __del__(self):
        self.close_workers()

    @staticmethod
    def _jsonify_value(val):
        if isinstance(val, np.ndarray):
            return dict(__type__='ndarray', value=val.tolist())
        if isinstance(val, tuple):
            return dict(__type__='tuple', value=[DESolver_Enhanced._jsonify_value(v) for v in val])
        if isinstance(val, list):
            return [DESolver_Enhanced._jsonify_value(v) for v in val]
        if isinstance(val, dict):
            return {k: DESolver_Enhanced._jsonify_value(v) for k, v in val.items()}
        return val

    @staticmethod
    def _dejsonify_value(val):
        if isinstance(val, dict):
            if val.get('__type__') == 'ndarray':
                return np.asarray(val['value'])
            if val.get('__type__') == 'tuple':
                return tuple(DESolver_Enhanced._dejsonify_value(v) for v in val['value'])
            return {k: DESolver_Enhanced._dejsonify_value(v) for k, v in val.items()}
        if isinstance(val, list):
            return [DESolver_Enhanced._dejsonify_value(v) for v in val]
        return val

    def _get_rng(self):
        for attr in ('random_number_generator', 'rng', '_random_number_generator'):
            if hasattr(self, attr):
                return getattr(self, attr)
        return None

    def _get_rng_state(self):
        rng = self._get_rng()
        if rng is None:
            return None
        if hasattr(rng, 'bit_generator') and hasattr(rng.bit_generator, 'state'):
            return dict(kind='bit_generator', value=self._jsonify_value(rng.bit_generator.state))
        if hasattr(rng, 'get_state'):
            return dict(kind='random_state', value=self._jsonify_value(rng.get_state()))
        return None

    def _set_rng_state(self, rng_state):
        if rng_state is None:
            return
        rng = self._get_rng()
        if rng is None:
            return
        kind = rng_state.get('kind')
        value = self._dejsonify_value(rng_state.get('value'))
        if kind == 'bit_generator' and hasattr(rng, 'bit_generator'):
            rng.bit_generator.state = value
        elif kind == 'random_state' and hasattr(rng, 'set_state'):
            rng.set_state(value)

    @property
    def state(self):
        state = dict(
            nfev=self._nfev,
            popsize=int(self.num_population_members / self.parameter_count),
            bounds=self.limits.T.tolist(),
            maxiter=self.maxiter,
            maxfun=self.maxfun,
            mutation=list(self.scale) if hasattr(self.scale, '__iter__') else self.scale,
            recombination=self.cross_over_probability,
            tol=self.tol,
            atol=self.atol,
            strategy=self.strategy,
            seed=self.seed,
            polish=bool(self.polish),
            disp=bool(self.disp),
            updating=self._updating,
            workers=self.workers,
            worker_mode=self.worker_mode,
            worker_count=self.worker_count,
            deferred_state=self._serialize_deferred_state(self._deferred_state),
            best_energy_by_feval=self.best_energy_by_feval.copy(),
            best_energy_by_generation=self.best_energy_by_generation.copy(),
            generation_index=int(self._generation_index),
            best_energy_seen=float(self._best_energy_seen),
            init=self.X.tolist(),
            nrg=self.population_energies.T.tolist(),
            constraints=list(self.constraints),
            constraint_violation=self.constraint_violation.tolist() if isinstance(self.constraint_violation, np.ndarray)
            else self.constraint_violation,
            feasible=list(map(bool, self.feasible)),
        )
        if getattr(self, 'dither', None) is not None:
            state['mutation'] = list(self.dither)
            state['dither'] = list(self.dither)
        else:
            state['mutation'] = list(self.scale) if hasattr(self.scale, '__iter__') else self.scale
            state['dither'] = None
        state['random_population_index'] = self._random_population_index.tolist()
        state['inited'] = bool(getattr(self, '_inited', True))
        state['rng_state'] = self._get_rng_state()
        state['state_version'] = 1
        return state.copy()

    @property
    def X(self):
        """The current population without internal scaling"""
        return self._scale_parameters(self.population)

    @property
    def Y(self):
        """The current population energies"""
        return self.population_energies.copy()

    @property
    def y(self):
        """The current best energy"""
        return self.population_energies[0]

    @property
    def best_by_feval(self):
        return self.best_energy_by_feval.copy()

    @property
    def best_by_generation(self):
        return self.best_energy_by_generation.copy()


class DESolver_Pbar(DESolver):
    def __init__(self, func, bounds, args=(), **kwargs):
        # wrap func with pbar updates
        def _func(parameters, *args):
            rv = func(parameters, *args)
            self.pbar_feval.update()
            self.pbar_gen_mutations.update()
            self.pbar_gens.update(1 / self.num_population_members)
            return rv

        super().__init__(_func, bounds, args, **kwargs)

        if not np.isfinite(self.maxfun):  # no max fun
            if not np.isfinite(self.maxiter):  # no max fun, no max iter/gen
                maxfeval = np.inf
            else:  # no max fun, max iter/gen
                self.maxfun = maxfeval = (self.maxiter + 1) * self.num_population_members
                self.maxiter = ceil(maxfeval / self.num_population_members)
        else:  # max fun
            if not np.isfinite(self.maxiter):  # max fun, no max iter/gen
                maxfeval = self.maxfun
            else:  # max fun, max iter/gen
                i = (self.maxiter + 1) * self.num_population_members  # by generations
                if i < self.maxfun:  # dictated by iter
                    self.maxfun = maxfeval = i
                    self.maxiter = ceil(self.maxfun / self.num_population_members)
                elif self.maxfun < i:  # dictated by fun
                    maxfeval = self.maxfun
                    self.maxiter = ceil(self.maxfun / self.num_population_members)
                else:
                    maxfeval = self.maxfun

        mut_total = self.num_population_members
        gen_initial = self._nfev / mut_total
        mut_initial = (self._nfev % mut_total)

        self.pbar_feval = tqdm(
            initial=self._nfev, total=maxfeval if np.isfinite(maxfeval) else 0,
            leave=True, ncols=80, desc='F-Evals',
            bar_format='{desc}: {percentage:.2f}%|{bar}| {n}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}{postfix}]')
        self.pbar_gens = tqdm(
            initial=gen_initial, total=self.maxiter,
            leave=True, ncols=80, desc='Generation',
            bar_format='{desc}: {percentage:.2f}%|{bar}| {n:.2f}/{total_fmt} [{rate_fmt}{postfix}]')
        self.pbar_gen_mutations = tqdm(
            initial=mut_initial, total=mut_total,
            leave=False, ncols=80, desc='Mutation',
            bar_format='{desc}: {percentage:.2f}%|{bar}| {n}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}{postfix}]')

    def __next__(self):
        self.pbar_gen_mutations.close()
        self.pbar_gen_mutations = tqdm(
            total=self.num_population_members,
            leave=False, ncols=80, desc='Mutation',
            bar_format='{desc}: {percentage:.2f}%|{bar}| {n}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}{postfix}]')

        try:
            x, nrg = DifferentialEvolutionSolver.__next__(self)
        except StopIteration as e:
            self._promote_lowest_energy()
            self.gen_callback()
            raise

        self.gen_callback()
        return self.x, self.y

    def solve(self):
        res = super().solve()
        self.pbar_feval.close()
        self.pbar_gens.close()
        self.pbar_gen_mutations.close()
        return res


__all__ = ['constrain', 'rescale', 'deadband', 'tuple_distance']
