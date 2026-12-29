import { useChartLoad, withChart } from './chartLoad.ts';

afterEach(() => {
  useChartLoad.setState(useChartLoad.getInitialState());
});

describe('withChart', () => {
  it('asks for the chart and runs once it is ready, once', () => {
    const act = vi.fn();
    withChart(act);
    expect(useChartLoad.getState().wanted).toBe(true);
    expect(act).not.toHaveBeenCalled();
    useChartLoad.setState({ ready: true });
    useChartLoad.setState({ ready: true });
    expect(act).toHaveBeenCalledTimes(1);
  });

  it('runs at once on a chart that is there', () => {
    useChartLoad.setState({ ready: true });
    const act = vi.fn();
    withChart(act);
    expect(act).toHaveBeenCalledTimes(1);
    expect(useChartLoad.getState().wanted).toBe(false);
  });
});
