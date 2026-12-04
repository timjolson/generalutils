import pytest
import os, sys, logging, json
from scipy.optimize import rosen
from scipy.optimize._differentialevolution import DifferentialEvolutionSolver
import numpy as np
import time

from generalutils.math import DESolver, DESolver_Pbar, DESolver_Enhanced

logging.basicConfig(filename='logs/test_math_desolver.log', filemode='w', level=logging.DEBUG)


def clear_file(filename):
    try:
        os.remove(filename)
    except FileNotFoundError:
        pass


def test_state():
    # make state
    des = DESolver(rosen, bounds=[(0, 2)] * 5)
    backup = des.state.copy()

    # make from state
    from_state = DESolver(rosen, **backup)

    # verify matching state (state includes population, energies, config options, etc.)
    assert des.state == from_state.state


def test_from_state_file():
    filename = "logs/desolver_from_state_file"
    clear_file(filename)

    # make file
    des = DESolver(rosen, bounds=[(0, 2)] * 5, popsize=12)
    json.dump(des.state, open(filename, 'w'), indent=4)

    # make from file
    from_state = DESolver(rosen, **json.load(open(filename, 'r')))

    # verify matching state (state includes population, energies, config options, etc.)
    assert des.state == from_state.state

    # This fails regularly, appears to be low level, inconsequential math error
    # Any differences between arrays should be extremely small (float error, etc.)
    assert np.allclose(des.population, from_state.population)
    logging.debug(f"diff\n{des.population - from_state.population}")

    res = from_state.solve()
    logging.debug(f"solution=\n{res}")
    # Make sure func can be solved when made from_state
    assert np.isclose(res.x, 1.0).all()
    assert np.isclose(res.fun, 0.0)

    # cleanup
    clear_file(filename)


def test_iterate_load_save():
    filename = 'logs/desolver_iterate_load_save'
    clear_file(filename)

    # iterate solver
    iters = 15
    popsize = 18

    # make file
    des = DESolver(rosen, bounds=[(0, 2)] * 5, popsize=popsize)
    json.dump(des.state, open(filename, 'w'))

    # load file
    des = DESolver(rosen, **json.load(open(filename, 'r')))

    # iterate some
    for i in range(iters):
        x, y = next(des)
        logging.debug(f"nfev:{des._nfev}  iteration/generation: {i} \tx:{x}\ty:{y}")
    assert des._nfev == (iters + 1) * popsize * des.parameter_count + 1
    assert des._nfev == (iters + 1) * des.num_population_members + 1
    des_state_backup = des.state

    # reload file
    del des
    des = DESolver(rosen, **des_state_backup)
    assert des._nfev == (iters + 1) * popsize * des.parameter_count + 1
    assert des._nfev == (iters + 1) * des.num_population_members + 1
    # solve
    assert np.isclose(des.solve().x, 1.0).all()

    # cleanup
    clear_file(filename)


def test_tqdm_maxfun_maxiter():
    des = DESolver_Pbar(lambda x: [rosen(x), time.sleep(.001)][0],
                   bounds=[(0, 2)] * 5,
                   popsize=2, maxiter=4, maxfun=30)
    des.solve()
    assert des.num_population_members == 10
    assert des._nfev == 31
    assert des.pbar_feval.n == 30
    assert des.pbar_gen_mutations.n == 0
    assert np.isclose(des.pbar_gens.n, 3.0)


def test_tqdm_maxfun_maxiter_2():
    des = DESolver_Pbar(lambda x: [rosen(x), time.sleep(.001)][0],
                   bounds=[(0, 2)] * 5,
                   popsize=2, maxiter=4, maxfun=31)
    des.solve()
    assert des.num_population_members == 10
    assert des._nfev == 32
    assert des.pbar_feval.n == 31
    assert des.pbar_gen_mutations.n == 1
    assert np.isclose(des.pbar_gens.n, 3.1)


def test_tqdm_maxiter_maxfun():
    des = DESolver_Pbar(lambda x: [rosen(x), time.sleep(.1)][0],
                   bounds=[(0, 2), (0, 2), (0, 2), (0, 2), (0, 2)],
                   popsize=2, maxiter=1, maxfun=30)
    des.solve()
    assert des.pbar_feval.n == 20
    assert des.pbar_gen_mutations.n == 0
    assert np.isclose(des.pbar_gens.n, 2.0)


def test_tqdm_maxiter_maxfun_0():
    des = DESolver_Pbar(lambda x: [rosen(x), time.sleep(.1)][0],
                   bounds=[(0, 2), (0, 2), (0, 2), (0, 2), (0, 2)],
                   popsize=2, maxiter=0, maxfun=30)
    des.solve()
    assert des.pbar_feval.n == 10
    assert des.pbar_gen_mutations.n == 10
    assert np.isclose(des.pbar_gens.n, 1.0)


def test_tqdm_maxiter():
    des = DESolver_Pbar(lambda x: [rosen(x), time.sleep(.1)][0],
                   bounds=[(0, 2), (0, 2), (0, 2), (0, 2), (0, 2)],
                   popsize=2, maxiter=2)
    des.solve()
    assert des.pbar_feval.n == 30
    assert des.pbar_gen_mutations.n == 0
    assert np.isclose(des.pbar_gens.n, 3.0)


def test_tqdm_maxfun():
    des = DESolver_Pbar(lambda x: [rosen(x), time.sleep(.1)][0],
                   bounds=[(0, 2), (0, 2), (0, 2), (0, 2), (0, 2)],
                   popsize=2, maxfun=23)
    des.solve()
    assert des.pbar_feval.n == 23
    assert des.pbar_gen_mutations.n == 3
    assert np.isclose(des.pbar_gens.n, 2.3)


def test_tqdm_maxiter_short():
    des = DESolver_Pbar(lambda x: [rosen(x), time.sleep(.1)][0],
                   bounds=[(0, 2), (0, 2), (0, 2), (0, 2), (0, 2)],
                   popsize=2, maxiter=1)
    des.solve()
    assert des.pbar_feval.n == 20
    assert des.pbar_gen_mutations.n == 0
    assert np.isclose(des.pbar_gens.n, 2.0)


def test_tqdm_resume():
    des = DESolver_Pbar(lambda x: [rosen(x), time.sleep(.1)][0],
                   bounds=[(0, 2)] * 5,
                   popsize=2, maxiter=1)
    des.solve()
    assert des.pbar_feval.n == 20
    assert des.pbar_gen_mutations.n == 0
    assert np.isclose(des.pbar_gens.n, 2.0)

    des = DESolver_Pbar(rosen, **des.state)
    assert des._nfev == 21
    assert des.pbar_feval.n == 21
    assert des.pbar_gen_mutations.n == 1
    assert des.pbar_gens.n == 2.1

    try:
        x, y = next(des)
    except StopIteration:
        pass

    assert des._nfev == 21
    assert des.pbar_feval.n == 21
    assert des.pbar_gen_mutations.n == 0
    assert np.isclose(des.pbar_gens.n, 2.1)

    state = des.state.copy()
    state.update(maxfun=30)
    des = DESolver_Pbar(rosen, **state)

    x, y = next(des)
    assert des._nfev == 31
    assert des.pbar_feval.n == 31
    assert des.pbar_gen_mutations.n == 10
    assert np.isclose(des.pbar_gens.n, 3.1)


def test_tqdm_resume_interrupted():
    des = DESolver_Pbar(lambda x: [rosen(x), time.sleep(.1)][0],
                   bounds=[(0, 2)] * 5,
                   popsize=2, maxfun=23)
    des.solve()
    assert des.pbar_feval.n == 23
    assert des.pbar_gen_mutations.n == 3
    assert np.isclose(des.pbar_gens.n, 2.3)

    state = des.state.copy()
    state['maxfun'] = 40
    des = DESolver_Pbar(rosen, **state)
    assert des._nfev == 24
    assert des.pbar_feval.n == 24
    assert des.pbar_gen_mutations.n == 4
    assert np.isclose(des.pbar_gens.n, 2.4)

    # should finish the generation?
    x, y = next(des)
    assert des._nfev == 34
    assert des.pbar_feval.n == 34
    assert des.pbar_gen_mutations.n == 10
    assert np.isclose(des.pbar_gens.n, 3.4)

    with pytest.raises(StopIteration):
        x, y = next(des)
    assert des._nfev == 41
    assert des.pbar_feval.n == 41
    assert des.pbar_gen_mutations.n == 7
    assert np.isclose(des.pbar_gens.n, 4.1)


def _sphere(x):
    return np.sum(np.square(x))


def test_enhanced_state_json_roundtrip():
    des = DESolver_Enhanced(
        _sphere,
        bounds=[(-5, 5)] * 3,
        seed=3,
        popsize=5,
        maxiter=8,
        tol=0,
        atol=0,
    )
    next(des)
    next(des)

    state_text = json.dumps(des.state)
    restored_state = json.loads(state_text)
    restored = DESolver_Enhanced(_sphere, **restored_state)

    x1, y1 = next(des)
    x2, y2 = next(restored)
    assert np.allclose(x1, x2)
    assert np.isclose(y1, y2)
    assert np.allclose(des.X, restored.X)
    assert np.allclose(des.Y, restored.Y)
    assert des._nfev == restored._nfev


def test_enhanced_resume_continuity_across_sessions():
    kwargs = dict(
        bounds=[(-5, 5)] * 3,
        seed=7,
        popsize=6,
        maxiter=12,
        tol=0,
        atol=0,
    )

    continuous = DESolver_Enhanced(_sphere, **kwargs)
    for _ in range(6):
        x_cont, y_cont = next(continuous)

    resumed = DESolver_Enhanced(_sphere, **kwargs)
    for _ in range(3):
        next(resumed)

    resumed = DESolver_Enhanced(_sphere, **json.loads(json.dumps(resumed.state)))
    for _ in range(3):
        x_res, y_res = next(resumed)

    assert np.allclose(x_cont, x_res)
    assert np.isclose(y_cont, y_res)
    assert np.allclose(continuous.X, resumed.X)
    assert np.allclose(continuous.Y, resumed.Y)
    assert continuous._nfev == resumed._nfev


def test_enhanced_inherits_scipy_base_directly():
    assert issubclass(DESolver_Enhanced, DifferentialEvolutionSolver)
    assert DESolver_Enhanced.__bases__[0] is DifferentialEvolutionSolver


def test_enhanced_best_energy_trends():
    des = DESolver_Enhanced(
        _sphere,
        bounds=[(-5, 5)] * 3,
        seed=11,
        popsize=5,
        maxiter=5,
        tol=0,
        atol=0,
    )
    next(des)
    next(des)
    next(des)

    by_feval = des.best_by_feval
    by_gen = des.best_by_generation

    assert len(by_feval) == des._nfev
    assert len(by_gen) == 3
    assert by_gen[-1]['nfev'] == des._nfev
    assert np.isclose(by_gen[-1]['best'], des.y)
    assert all(by_feval[i]['best'] <= by_feval[i - 1]['best'] for i in range(1, len(by_feval)))
    assert all(by_gen[i]['best'] <= by_gen[i - 1]['best'] for i in range(1, len(by_gen)))
    des.close_workers()


def test_enhanced_best_energy_trends_resume_continuity():
    kwargs = dict(
        bounds=[(-5, 5)] * 3,
        seed=13,
        popsize=5,
        maxiter=8,
        tol=0,
        atol=0,
    )

    continuous = DESolver_Enhanced(_sphere, **kwargs)
    resumed = DESolver_Enhanced(_sphere, **kwargs)
    for _ in range(2):
        next(continuous)
        next(resumed)

    resumed = DESolver_Enhanced(_sphere, **json.loads(json.dumps(resumed.state)))
    next(continuous)
    next(resumed)

    _assert_best_history_equalish(continuous.best_by_feval, resumed.best_by_feval)
    _assert_best_history_equalish(continuous.best_by_generation, resumed.best_by_generation)
    continuous.close_workers()
    resumed.close_workers()


def test_enhanced_workers_threads_state_roundtrip():
    des = DESolver_Enhanced(
        _sphere,
        bounds=[(-5, 5)] * 3,
        seed=17,
        popsize=5,
        maxiter=8,
        tol=0,
        atol=0,
        worker_mode='threads',
        worker_count=2,
    )
    next(des)
    state = json.loads(json.dumps(des.state))
    restored = DESolver_Enhanced(_sphere, **state)
    try:
        assert state['worker_mode'] == 'threads'
        assert state['worker_count'] == 2
        x1, y1 = next(des)
        x2, y2 = next(restored)
        assert np.allclose(x1, x2)
        assert np.isclose(y1, y2)
    finally:
        des.close_workers()
        restored.close_workers()


def test_enhanced_workers_processes_optional():
    des = DESolver_Enhanced(
        _sphere,
        bounds=[(-5, 5)] * 3,
        seed=19,
        popsize=5,
        maxiter=4,
        tol=0,
        atol=0,
        worker_mode='processes',
        worker_count=2,
    )
    try:
        x, y = next(des)
        assert x.shape == (3,)
        assert np.isfinite(y)
        assert des.state['worker_mode'] == 'processes'
        assert des.state['worker_count'] == 2
    finally:
        des.close_workers()


def test_enhanced_workers_mode_conflict():
    with pytest.raises(ValueError):
        DESolver_Enhanced(
            _sphere,
            bounds=[(-5, 5)] * 3,
            workers=2,
            worker_mode='threads',
        )


def _sleep_sphere(x):
    time.sleep(0.01)
    return np.sum(np.square(x))


class _CallbackDESolverEnhanced(DESolver_Enhanced):
    def __init__(self, *args, **kwargs):
        self.callback_results = []
        super().__init__(*args, **kwargs)

    def feval_callback(self, solver, parameters, rv, *args):
        self.callback_results.append((np.asarray(parameters), float(rv)))


def _assert_best_history_equalish(left, right):
    assert len(left) == len(right)
    for l, r in zip(left, right):
        assert l['nfev'] == r['nfev']
        if 'generation' in l or 'generation' in r:
            assert l['generation'] == r['generation']
        assert np.isclose(l['best'], r['best'])


class _InterruptingDESolverEnhanced(DESolver_Enhanced):
    def __init__(self, *args, **kwargs):
        self.raise_on_callback = False
        self.interrupt_after = None
        self.callback_count = 0
        super().__init__(*args, **kwargs)

    def feval_callback(self, solver, parameters, rv, *args):
        self.callback_count += 1
        if self.raise_on_callback and self.interrupt_after is not None and self.callback_count >= self.interrupt_after:
            raise KeyboardInterrupt("intentional interrupt for checkpoint test")


def test_enhanced_workers_wait_and_report_threads():
    des = _CallbackDESolverEnhanced(
        _sleep_sphere,
        bounds=[(-5, 5)] * 3,
        seed=23,
        popsize=4,
        maxiter=1,
        tol=0,
        atol=0,
        worker_mode='threads',
        worker_count=2,
    )
    try:
        start = time.perf_counter()
        next(des)
        elapsed = time.perf_counter() - start

        assert elapsed >= 0.02
        assert len(des.callback_results) == des._nfev
        assert des._pending_futures == []
        assert len(des._last_worker_results) > 0
    finally:
        des.close_workers()


def test_enhanced_resume_with_different_workers_after_interrupt():
    kwargs = dict(
        bounds=[(-5, 5)] * 3,
        seed=31,
        popsize=5,
        maxiter=8,
        tol=0,
        atol=0,
    )

    baseline = DESolver_Enhanced(_sleep_sphere, worker_mode='threads', worker_count=1, **kwargs)
    interrupted = _InterruptingDESolverEnhanced(_sleep_sphere, worker_mode='threads', worker_count=4, **kwargs)
    resumed = None
    try:
        # first generation complete in both paths
        next(baseline)
        next(interrupted)

        # second generation interrupted after partial worker completion
        interrupted.raise_on_callback = True
        interrupted.interrupt_after = 2
        interrupted.callback_count = 0
        with pytest.raises(KeyboardInterrupt):
            next(interrupted)

        state = interrupted.state.copy()
        assert state['deferred_state'] is not None
        partial = np.asarray(state['deferred_state']['trial_energies'])
        assert np.isfinite(partial).sum() >= 2

        # resume with different worker mode/count
        state['worker_mode'] = 'processes'
        state['worker_count'] = 1
        resumed = DESolver_Enhanced(_sleep_sphere, **json.loads(json.dumps(state)))

        x_base, y_base = next(baseline)
        x_res, y_res = next(resumed)
        assert np.allclose(x_base, x_res)
        assert np.isclose(y_base, y_res)
        assert np.allclose(baseline.X, resumed.X)
        assert np.allclose(baseline.Y, resumed.Y)
        _assert_best_history_equalish(baseline.best_by_feval, resumed.best_by_feval)
        _assert_best_history_equalish(baseline.best_by_generation, resumed.best_by_generation)
    finally:
        baseline.close_workers()
        interrupted.close_workers()
        if resumed is not None:
            resumed.close_workers()


def test_enhanced_workers_processes_state_roundtrip():
    des = DESolver_Enhanced(
        _sphere,
        bounds=[(-5, 5)] * 3,
        seed=29,
        popsize=5,
        maxiter=8,
        tol=0,
        atol=0,
        worker_mode='processes',
        worker_count=2,
    )
    next(des)
    state = json.loads(json.dumps(des.state))
    restored = DESolver_Enhanced(_sphere, **state)
    try:
        assert state['worker_mode'] == 'processes'
        assert state['worker_count'] == 2
        x1, y1 = next(des)
        x2, y2 = next(restored)
        assert np.allclose(x1, x2)
        assert np.isclose(y1, y2)
    finally:
        des.close_workers()
        restored.close_workers()
