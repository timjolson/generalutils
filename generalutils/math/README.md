# generalutils.math

    constrain(val, less_lim, more_lim):
        Constrains a value to between provided limits.
    
        :param val: number, value to constrain
        :param more_lim: number, upper constraint
        :param less_lim: number, lower constraint
        :return: number

    rescale(val, in_low, in_high, out_low, out_high, outside='constrain'):
        Rescales val in the input range in_low:in_high to the output range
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

    deadband(val, deadband, center=0.0, lower_deadband=None, smooth=False):
        Applies a deadband to `val` about `center`. If `lower_deadband` is not provided,
        `deadband` is considered a magnitude around `center`.
    
        If `val` falls inside of deadband around `default`, returns `center`, otherwise returns `val`.
    
        :param val: number, value on which to ignore values within deadband
        :param deadband: positive number, range of values above `default` to ignore
        :param lower_deadband: positive number, range of values below `default` to ignore
        :param center: number, about which to apply deadband
        :param smooth: bool, whether to recalculate values for a smooth transition out of deadband zone
        :return: number, deadband filtered `val`

    tuple_distance(x, y)
        Calculate euclidean distance between two tuples. Tuple lengths must match.

        :param X: (#, #, ..., #)
        :param Y: (#, #, ..., #)
        :return: float, sum of distances between each pair of elements


### generalutils.math.DESolver
Extension of class version of [scipy.optimize.differential_evolution](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.differential_evolution.html) that can be saved and reloaded.

Also see: scipy.optimize._differentialevolution.DifferentialEvolutionSolver

DESolver_Pbar is the same class with progress bars.

### generalutils.math.DESolver_Enhanced
Extension of scipy's `DifferentialEvolutionSolver` that adds deterministic session continuity
by storing and restoring solver state, including RNG state, in `state`.

Use this class when you need stop/save/resume behavior that continues the same optimization
path after restoring from serialized state.

Trend helpers:

- `best_by_feval`: copy of best-energy trend over function evaluations
- `best_by_generation`: copy of best-energy trend over generations

Additional state entries:

- `rng_state`: serialized random generator state used by scipy differential evolution
- `state_version`: integer marker for saved state format
- `worker_mode`: `threads` or `processes` when built-in parallel workers are enabled
- `worker_count`: number of thread/process workers used for evaluation mapping
- `best_energy_by_feval`: best-energy trend sampled at each completed function evaluation
- `best_energy_by_generation`: best-energy trend sampled at each completed generation

Optional built-in parallel workers:

- `worker_mode='threads'` to use `concurrent.futures.ThreadPoolExecutor`
- `worker_mode='processes'` to use `concurrent.futures.ProcessPoolExecutor`
- `worker_count=<int>` to set worker count (defaults to CPU count when omitted)
- Worker evaluations are synchronized per iteration; `next()` waits for workers to finish and collect results.
- Interrupted evaluations preserve completed results in saved state, and resume can use a different worker mode/count.

Example:

    import json
    from generalutils.math import DESolver_Enhanced

    des = DESolver_Enhanced(func, bounds=[(-5, 5)] * 3, seed=7)
    next(des)

    # Save solver state between sessions
    saved = json.dumps(des.state)

    # Restore and continue
    resumed = DESolver_Enhanced(func, **json.loads(saved))
    next(resumed)

Thread workers example:

    import json
    from generalutils.math import DESolver_Enhanced

    def objective(parameters):
        # Thread workers are useful when objective evaluations spend significant
        # time waiting on I/O or otherwise release the GIL.
        return sum(value * value for value in parameters)

    des = DESolver_Enhanced(
        objective,
        bounds=[(-5, 5)] * 3,
        seed=7,
        worker_mode='threads',
        worker_count=4,
    )

    # Each next/des.solve step waits for the current batch and reports callbacks
    # and completed energies before advancing.
    for _ in range(5):
        best_parameters, best_energy = next(des)

    saved = json.dumps(des.state)

    # Threads can be resumed as threads, or as processes, with a different count.
    resumed = DESolver_Enhanced(objective, **json.loads(saved))
    resumed.close_workers()

Process workers example:

    from generalutils.math import DESolver_Enhanced

    def objective(parameters):
        # For process workers, the objective and supporting data should be
        # top-level, picklable objects. Put pool creation in a main guard when
        # running a script.
        return sum(value * value for value in parameters)

    def run():
        des = DESolver_Enhanced(
            objective,
            bounds=[(-5, 5)] * 3,
            seed=7,
            worker_mode='processes',
            worker_count=4,
            maxiter=20,
        )
        result = des.solve()
        print(result.x, result.fun)
        des.close_workers()

    if __name__ == '__main__':
        run()

Changing worker configuration while resuming:

    # Resume with two thread workers instead of the saved process/thread configuration.
    state = json.loads(saved)
    state['worker_mode'] = 'threads'
    state['worker_count'] = 2
    resumed = DESolver_Enhanced(objective, **state)

    # Completed energies already present in a deferred_state checkpoint remain
    # there; only unfinished evaluations are scheduled again.
    next(resumed)
    print(resumed.best_by_feval)
    print(resumed.best_by_generation)

    from differential_evolver import DESolver
    import json
    
    # Make the object
    des = DESolver(func, bounds, ...)
    
    # Save the object's state to a file
    json.dump(des.state, open(file, 'w'))
    
    # Load an object from a file
    reloaded = DESolver(func, args, **json.loads(open(file, 'r')))
    
    # Save the object's state in memory
    backup = des.state.copy()
    
    # Continue solving/iterating as usual
    x, y = next(des)
    # or
    des.solve()
